"""WhatsApp message generation tool for the Banking CRM agent.

Fetches full customer context from SQLite and calls the LiteLLM (OpenAI-
compatible) proxy directly to produce a genuine, template-free personalized
outreach message. Returns a plain dict; never raises (API errors are caught
and returned).
"""
import json

from openai import OpenAI

import config
from src.database.connection import execute_query
from banking_crm_agent.tools.data_retrieval import get_transaction_summary

_PRODUCT_NAMES = {
    "personal_loan": "Personal Loan",
    "home_loan": "Home Loan",
    "mutual_fund_sip": "Mutual Fund SIP",
    "credit_card_upgrade": "Credit Card Upgrade",
    "fixed_deposit": "Fixed Deposit",
}


def _detect_tone(message: str) -> str:
    """Heuristically classify the message tone."""
    lower = message.lower()
    if any(w in lower for w in ["today", "limited", "now", "hurry", "don't miss"]):
        return "urgent"
    if any(w in lower for w in ["rate", "eligible", "details", "documents", "process"]):
        return "informational"
    return "friendly"


def generate_whatsapp_message(
    customer_id: str,
    product: str,
    rm_name: str = "Your Relationship Manager",
) -> dict:
    """Generate a personalized WhatsApp outreach message for a customer.

    Fetches full customer context (profile, transactions, loan history) and
    calls the Gemini API to generate a genuine, personalized message.
    Does NOT use templates — every message is individually generated.

    Args:
        customer_id: The unique customer ID.
        product: Product ID to pitch (e.g. "personal_loan", "mutual_fund_sip").
        rm_name: Name of the Relationship Manager sending the message.

    Returns:
        dict with keys:
          - customer_id, customer_name, product
          - message: WhatsApp-formatted message text (under 200 words)
          - message_tone: "friendly" | "urgent" | "informational"
          - personalization_hooks: list of what was used to personalize
    """
    try:
        rows = execute_query("SELECT * FROM customers WHERE id = ?", (customer_id,))
        if not rows:
            return {"error": f"Customer {customer_id} not found",
                    "customer_id": customer_id}
        customer = rows[0]
        customer["products_held"] = (
            json.loads(customer["products_held"]) if customer["products_held"] else []
        )

        transaction_summary = get_transaction_summary(customer_id)

        loans = execute_query(
            "SELECT loan_type, status, months_remaining, tenure_months FROM loans "
            "WHERE customer_id = ?",
            (customer_id,),
        )
        if loans:
            loan_status = "; ".join(
                f"{loan['loan_type']} ({loan['status']}, "
                f"{loan['months_remaining']}/{loan['tenure_months']} months left)"
                for loan in loans
            )
        else:
            loan_status = "No loans on record"

        product_name = _PRODUCT_NAMES.get(product, product)

        hooks = [
            f"city: {customer['city']}",
            f"relationship: {customer['relationship_years']} years",
            f"income trend: {transaction_summary.get('income_trend', 'n/a')}",
            f"loan status: {loan_status}",
        ]

        if not config.LITELLM_API_KEY or not config.LITELLM_API_BASE:
            return {"error": "LITELLM_API_KEY / LITELLM_API_BASE not configured",
                    "customer_id": customer_id, "customer_name": customer["name"],
                    "product": product}

        client = OpenAI(
            api_key=config.LITELLM_API_KEY,
            base_url=config.LITELLM_API_BASE,
        )

        prompt = f"""You are a warm, helpful Relationship Manager writing a WhatsApp message.

Customer Profile:
- Name: {customer['name']}, City: {customer['city']}
- Income: ₹{customer['income_monthly']:,.0f}/month, Credit Score: {customer['credit_score']}
- Banking relationship: {customer['relationship_years']} years
- Products held: {', '.join(customer['products_held']) or 'none'}
- Transaction insight: {transaction_summary}
- Loan status: {loan_status}

Product to pitch: {product_name}
RM Name: {rm_name}

Write a personalized WhatsApp message that:
- Addresses the customer by first name only
- References 2-3 specific personal details from the profile above
- Is under 200 words
- Uses a warm, conversational tone — NOT corporate or salesy
- Is formatted for WhatsApp (line breaks, no markdown symbols)
- Ends with a soft, friendly CTA
- Signs off with the RM name

Return ONLY the message text. No preamble, no explanation."""

        response = client.chat.completions.create(
            model=config.MESSAGE_MODEL,
            messages=[{"role": "user", "content": prompt}],
        )
        message_text = (response.choices[0].message.content or "").strip()

        return {
            "customer_id": customer_id,
            "customer_name": customer["name"],
            "product": product,
            "message": message_text,
            "message_tone": _detect_tone(message_text),
            "personalization_hooks": hooks,
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "customer_id": customer_id, "product": product}
