"""Unit tests for the CRM tools (pure SQLite — no API key needed)."""
import pytest

from banking_crm_agent.tools.data_retrieval import (
    get_transaction_summary,
    query_customers,
)
from banking_crm_agent.tools.recommendations import get_product_recommendations
from banking_crm_agent.tools.scoring import (
    calculate_propensity_score,
    score_customers_batch,
)
from src.database.seed import run_seed


@pytest.fixture(scope="session", autouse=True)
def seed_database():
    """Seed the database once for the whole test session."""
    run_seed()


def test_query_customers_no_filters():
    result = query_customers()
    assert result["count"] > 0


def test_query_customers_income_filter():
    result = query_customers(min_income=80000)
    for c in result["customers"]:
        assert c["income_monthly"] >= 80000


def test_query_customers_missing_product():
    result = query_customers(missing_product="personal_loan", limit=20)
    for c in result["customers"]:
        assert "personal_loan" not in c["products_held"]


def test_transaction_summary_structure():
    customers = query_customers(limit=1)["customers"]
    summary = get_transaction_summary(customers[0]["id"])
    assert "avg_monthly_salary" in summary
    assert "emi_burden_ratio" in summary
    assert summary["income_trend"] in ["growing", "stable", "declining"]


def test_propensity_score_range():
    customers = query_customers(limit=10)["customers"]
    for c in customers:
        result = calculate_propensity_score(c["id"])
        assert 0 <= result["propensity_score"] <= 100


def test_npa_customer_gets_zero_score():
    from src.database.connection import execute_query

    npa_customers = execute_query(
        "SELECT DISTINCT customer_id FROM loans WHERE status='npa'"
    )
    if npa_customers:
        result = calculate_propensity_score(npa_customers[0]["customer_id"])
        assert result["propensity_score"] == 0


def test_score_customers_batch_sorted():
    ids = [c["id"] for c in query_customers(limit=10)["customers"]]
    result = score_customers_batch(ids)
    scores = [c["propensity_score"] for c in result["scored_customers"]]
    assert scores == sorted(scores, reverse=True)


def test_product_recommendations_all_eligible():
    customers = query_customers(limit=5)["customers"]
    result = get_product_recommendations(customers[0]["id"])
    for rec in result["recommendations"]:
        assert rec["match_score"] >= 0
