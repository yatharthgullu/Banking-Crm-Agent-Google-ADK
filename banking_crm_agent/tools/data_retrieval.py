"""Data-retrieval tools for the Banking CRM agent.

These functions query the SQLite database and return plain dicts (never Pydantic
models) so ADK can serialize them as JSON back to the LLM. All errors are caught
and returned as `{"error": ..., "customers": []}` rather than raised.
"""
import json
from datetime import date, timedelta

from src.database.connection import execute_query

TODAY = date(2026, 6, 23)


def query_customers(
    min_income: float = 0.0,
    max_income: float = 0.0,
    min_credit_score: int = 0,
    city: str = "",
    employment_type: str = "",
    has_product: str = "",
    missing_product: str = "",
    min_relationship_years: float = 0.0,
    no_active_personal_loan: bool = False,
    not_contacted_in_days: int = 0,
    limit: int = 100,
) -> dict:
    """Query the customer database with flexible filters.

    Use this tool to retrieve a list of customers matching given criteria.
    Always call this first before scoring or generating messages.
    Omit a filter (or pass its neutral default of 0 / empty string) to skip it.

    Args:
        min_income: Minimum monthly income in INR (e.g. 50000 for ₹50k+); 0 = no filter.
        max_income: Maximum monthly income in INR; 0 = no filter.
        min_credit_score: Minimum CIBIL credit score (300-900); 0 = no filter.
        city: Filter by city name (e.g. "Mumbai", "Delhi"); empty = no filter.
        employment_type: One of "salaried", "self_employed", "business"; empty = no filter.
        has_product: Return only customers who hold this product ID; empty = no filter.
        missing_product: Return only customers who do NOT hold this product ID; empty = no filter.
        min_relationship_years: Minimum years the customer has banked with us; 0 = no filter.
        no_active_personal_loan: If True, exclude customers with active personal loans.
        not_contacted_in_days: Return customers not contacted for this many days; 0 = no filter.
        limit: Maximum number of customers to return (default 100).

    Returns:
        dict with keys:
          - customers: list of customer dicts
          - count: total number of results
          - filters_applied: summary of what filters were used
    """
    try:
        clauses: list[str] = []
        params: list = []
        applied: dict = {}

        if min_income:
            clauses.append("income_monthly >= ?")
            params.append(min_income)
            applied["min_income"] = min_income
        if max_income:
            clauses.append("income_monthly <= ?")
            params.append(max_income)
            applied["max_income"] = max_income
        if min_credit_score:
            clauses.append("credit_score >= ?")
            params.append(min_credit_score)
            applied["min_credit_score"] = min_credit_score
        if city:
            clauses.append("LOWER(city) = ?")
            params.append(city.lower())
            applied["city"] = city
        if employment_type:
            clauses.append("employment_type = ?")
            params.append(employment_type)
            applied["employment_type"] = employment_type
        if min_relationship_years:
            clauses.append("relationship_years >= ?")
            params.append(min_relationship_years)
            applied["min_relationship_years"] = min_relationship_years
        if not_contacted_in_days:
            cutoff = (TODAY - timedelta(days=not_contacted_in_days)).isoformat()
            clauses.append("(last_contact_date IS NULL OR last_contact_date <= ?)")
            params.append(cutoff)
            applied["not_contacted_in_days"] = not_contacted_in_days

        if no_active_personal_loan:
            clauses.append(
                "id NOT IN (SELECT customer_id FROM loans "
                "WHERE loan_type='personal' AND status='active')"
            )
            applied["no_active_personal_loan"] = True

        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        sql = f"SELECT * FROM customers{where} LIMIT ?"
        rows = execute_query(sql, tuple(params) + (max(limit * 4, limit),))

        customers = []
        for row in rows:
            products = json.loads(row["products_held"]) if row["products_held"] else []
            # Product membership filters applied in Python (JSON column).
            if has_product and has_product not in products:
                continue
            if missing_product and missing_product in products:
                applied["missing_product"] = missing_product
                continue
            if has_product:
                applied["has_product"] = has_product
            row["products_held"] = products
            customers.append(row)
            if len(customers) >= limit:
                break

        return {
            "customers": customers,
            "count": len(customers),
            "filters_applied": applied or {"none": "all customers"},
        }
    except Exception as exc:  # noqa: BLE001 - tool must never raise
        return {"error": str(exc), "customers": [], "count": 0, "filters_applied": {}}


def get_transaction_summary(customer_id: str) -> dict:
    """Get a 12-month transaction summary for a specific customer.

    Computes average monthly salary, EMI burden ratio, top spending
    categories, months since last salary credit, and income trend.

    Args:
        customer_id: The unique customer ID (e.g. "cust_0042").

    Returns:
        dict with keys:
          - customer_id, avg_monthly_salary, emi_burden_ratio,
            top_spending_categories, months_since_last_credit, income_trend
          - error: error message if customer not found
    """
    try:
        cust = execute_query(
            "SELECT * FROM customers WHERE id = ?", (customer_id,)
        )
        if not cust:
            return {"error": f"Customer {customer_id} not found", "customer_id": customer_id}

        credits = execute_query(
            "SELECT date, amount FROM transactions WHERE customer_id = ? "
            "AND type='credit' AND category='salary' ORDER BY date",
            (customer_id,),
        )
        debits = execute_query(
            "SELECT category, amount FROM transactions WHERE customer_id = ? "
            "AND type='debit'",
            (customer_id,),
        )

        salaries = [c["amount"] for c in credits]
        avg_salary = round(sum(salaries) / len(salaries), 2) if salaries else 0.0

        # EMI burden = total active EMI / avg monthly salary
        loans = execute_query(
            "SELECT emi FROM loans WHERE customer_id = ? AND status='active'",
            (customer_id,),
        )
        total_emi = sum(loan["emi"] for loan in loans)
        emi_burden = round(total_emi / avg_salary, 3) if avg_salary else 0.0

        cat_totals: dict[str, float] = {}
        for d in debits:
            cat_totals[d["category"]] = cat_totals.get(d["category"], 0.0) + d["amount"]
        top_cats = sorted(cat_totals, key=cat_totals.get, reverse=True)[:3]

        # Months since last salary credit
        if credits:
            last = date.fromisoformat(credits[-1]["date"])
            months_since = (TODAY.year - last.year) * 12 + (TODAY.month - last.month)
        else:
            months_since = 99

        # Income trend: compare first-third avg to last-third avg
        trend = "stable"
        if len(salaries) >= 6:
            third = len(salaries) // 3
            early = sum(salaries[:third]) / third
            late = sum(salaries[-third:]) / third
            if late > early * 1.05:
                trend = "growing"
            elif late < early * 0.95:
                trend = "declining"

        return {
            "customer_id": customer_id,
            "avg_monthly_salary": avg_salary,
            "emi_burden_ratio": emi_burden,
            "top_spending_categories": top_cats,
            "months_since_last_credit": months_since,
            "income_trend": trend,
        }
    except Exception as exc:  # noqa: BLE001
        return {"error": str(exc), "customer_id": customer_id}
