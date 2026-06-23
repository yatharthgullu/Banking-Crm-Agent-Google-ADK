"""Product recommendation tool for the Banking CRM agent.

Matches a customer's profile against every product's eligibility rules and
returns only products the customer qualifies for, ranked by a match score.
Returns plain dicts; never raises.
"""
import json

from src.database.connection import execute_query
from banking_crm_agent.tools.data_retrieval import get_transaction_summary


def get_product_recommendations(customer_id: str) -> dict:
    """Get eligible product recommendations for a customer.

    Matches customer profile against all product eligibility rules.
    Returns only products the customer qualifies for, ranked by match score.

    Args:
        customer_id: The unique customer ID.

    Returns:
        dict with keys:
          - customer_id, customer_name
          - recommendations: list of dicts, each with:
              product_id, product_name, match_score (0-100),
              reason_codes (list of strings), blockers (list of strings)
    """
    try:
        rows = execute_query("SELECT * FROM customers WHERE id = ?", (customer_id,))
        if not rows:
            return {"error": f"Customer {customer_id} not found",
                    "customer_id": customer_id, "recommendations": []}
        cust = rows[0]
        held = json.loads(cust["products_held"]) if cust["products_held"] else []
        rel_months = cust["relationship_years"] * 12

        summary = get_transaction_summary(customer_id)
        emi_ratio = summary.get("emi_burden_ratio", 0.0)

        products = execute_query("SELECT * FROM products")
        recommendations = []

        for p in products:
            if p["id"] in held:
                continue
            eligible_types = json.loads(p["eligible_employment_types"])
            reason_codes: list[str] = []
            blockers: list[str] = []

            if cust["income_monthly"] >= p["min_income"]:
                reason_codes.append("income_ok")
            else:
                blockers.append("income_below_min")
            if cust["credit_score"] >= p["min_credit_score"]:
                reason_codes.append("credit_ok")
            else:
                blockers.append("credit_below_min")
            if rel_months >= p["min_relationship_months"]:
                reason_codes.append("tenure_ok")
            else:
                blockers.append("relationship_too_short")
            if emi_ratio <= p["max_emi_burden_ratio"]:
                reason_codes.append("emi_headroom")
            else:
                blockers.append("emi_burden_too_high")
            if cust["employment_type"] in eligible_types:
                reason_codes.append("employment_ok")
            else:
                blockers.append("employment_not_eligible")

            if blockers:
                continue  # only return products the customer qualifies for

            match_score = int(round(len(reason_codes) / 5 * 100))
            recommendations.append({
                "product_id": p["id"],
                "product_name": p["name"],
                "match_score": match_score,
                "reason_codes": reason_codes,
                "blockers": blockers,
            })

        recommendations.sort(key=lambda r: r["match_score"], reverse=True)
        return {
            "customer_id": customer_id,
            "customer_name": cust["name"],
            "recommendations": recommendations,
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "customer_id": customer_id, "recommendations": []}
