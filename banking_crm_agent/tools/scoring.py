"""Propensity scoring tools for the Banking CRM agent.

Implements an interpretable, rule-based propensity score (0-100) for personal
loan conversion across five weighted dimensions. All functions return plain
dicts and never raise.
"""
import json

import config
from src.database.connection import execute_query
from banking_crm_agent.tools.data_retrieval import get_transaction_summary


def _credit_points(score: int) -> int:
    if score >= 750:
        return 30
    if score >= 700:
        return 22
    if score >= 650:
        return 14
    if score >= 600:
        return 6
    return 0


def _income_points(income: float) -> int:
    if income >= 100000:
        return 25
    if income >= 75000:
        return 18
    if income >= 50000:
        return 12
    if income >= 30000:
        return 6
    return 0


def _relationship_points(years: float) -> int:
    if years >= 4:
        return 20
    if years >= 2:
        return 14
    if years >= 1:
        return 8
    return 2


def _emi_points(ratio: float) -> int:
    if ratio < 0.20:
        return 15
    if ratio < 0.30:
        return 11
    if ratio < 0.45:
        return 6
    if ratio < 0.55:
        return 2
    return 0


def _loan_history_points(loans: list[dict]) -> tuple[int, bool]:
    """Return (points, is_npa). NPA overrides the entire score to 0."""
    if any(loan["status"] == "npa" for loan in loans):
        return 0, True
    active = [loan for loan in loans if loan["status"] == "active"]
    closed = [loan for loan in loans if loan["status"] == "closed"]
    if not loans:
        return 8, False
    if closed and not active:
        return 10, False
    for loan in active:
        if loan["tenure_months"] and loan["months_remaining"] / loan["tenure_months"] < 0.30:
            return 6, False
    return 0, False


def calculate_propensity_score(customer_id: str) -> dict:
    """Calculate personal loan conversion propensity score (0-100) for a customer.

    Scores on 5 weighted dimensions:
      - credit_score (30 pts): 750+=30, 700-749=22, 650-699=14, 600-649=6, <600=0
      - income_level (25 pts): 100k+=25, 75-100k=18, 50-75k=12, 30-50k=6, <30k=0
      - relationship_depth (20 pts): 4+yrs=20, 2-4yrs=14, 1-2yrs=8, <1yr=2
      - emi_burden (15 pts): <20%=15, 20-30%=11, 30-45%=6, 45-55%=2, >55%=0
      - loan_history (10 pts): closed+none_active=10, no_loans=8, <30%_remaining=6,
                                active_loan=0, NPA overrides entire score to 0

    Args:
        customer_id: The unique customer ID.

    Returns:
        dict with keys:
          - customer_id, customer_name, city, propensity_score (int 0-100),
            score_breakdown (dict of dimension->points),
            score_explanation (human-readable string),
            top_product_recommendation
    """
    try:
        rows = execute_query("SELECT * FROM customers WHERE id = ?", (customer_id,))
        if not rows:
            return {"error": f"Customer {customer_id} not found", "customer_id": customer_id}
        cust = rows[0]

        summary = get_transaction_summary(customer_id)
        emi_ratio = summary.get("emi_burden_ratio", 0.0)

        loans = execute_query(
            "SELECT status, tenure_months, months_remaining FROM loans WHERE customer_id = ?",
            (customer_id,),
        )

        breakdown = {
            "credit_score": _credit_points(cust["credit_score"]),
            "income_level": _income_points(cust["income_monthly"]),
            "relationship_depth": _relationship_points(cust["relationship_years"]),
            "emi_burden": _emi_points(emi_ratio),
        }
        loan_pts, is_npa = _loan_history_points(loans)
        breakdown["loan_history"] = loan_pts

        if is_npa:
            score = 0
            explanation = "Disqualified: customer has an NPA (non-performing) loan."
        else:
            score = sum(breakdown.values())
            top_dim = max(breakdown, key=breakdown.get)
            explanation = (
                f"Score {score}/100. Strongest factor: {top_dim} "
                f"({breakdown[top_dim]} pts). Credit {cust['credit_score']}, "
                f"income ₹{cust['income_monthly']:,.0f}, "
                f"{cust['relationship_years']}yr relationship, "
                f"EMI burden {emi_ratio:.0%}."
            )

        # Lightweight top recommendation
        held = json.loads(cust["products_held"]) if cust["products_held"] else []
        if "personal_loan" not in held and score >= config.PROPENSITY_THRESHOLD:
            top_reco = "personal_loan"
        elif "mutual_fund_sip" not in held and cust["income_monthly"] >= 30000:
            top_reco = "mutual_fund_sip"
        else:
            top_reco = "fixed_deposit"

        return {
            "customer_id": customer_id,
            "customer_name": cust["name"],
            "city": cust["city"],
            "propensity_score": int(score),
            "score_breakdown": breakdown,
            "score_explanation": explanation,
            "top_product_recommendation": top_reco,
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "customer_id": customer_id}


def score_customers_batch(customer_ids: list) -> dict:
    """Score multiple customers and return them ranked by propensity score.

    Call this after query_customers to score all candidates at once.
    Returns only customers with valid scores, sorted highest first.

    Args:
        customer_ids: List of customer ID strings to score.

    Returns:
        dict with keys:
          - scored_customers: list of scored customer dicts (highest score first)
          - total_scored: int
          - above_threshold: int (count with score >= PROPENSITY_THRESHOLD)
    """
    try:
        scored = []
        for cid in customer_ids:
            result = calculate_propensity_score(cid)
            if "error" not in result:
                scored.append(result)
        scored.sort(key=lambda r: r["propensity_score"], reverse=True)
        above = sum(
            1 for r in scored if r["propensity_score"] >= config.PROPENSITY_THRESHOLD
        )
        return {
            "scored_customers": scored,
            "total_scored": len(scored),
            "above_threshold": above,
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "scored_customers": [], "total_scored": 0,
                "above_threshold": 0}
