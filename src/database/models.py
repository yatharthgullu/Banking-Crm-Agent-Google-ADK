"""Pydantic v2 data models for the Banking CRM domain.

These models describe the shape of records stored in SQLite and the structured
results produced by the scoring and message-generation tools. Tool functions
return plain dicts (ADK requirement); these models document and validate the
shapes those dicts conform to.
"""
from datetime import date
from typing import Literal

from pydantic import BaseModel


class Customer(BaseModel):
    """A banking customer profile."""

    id: str
    name: str
    age: int
    city: str
    employment_type: Literal["salaried", "self_employed", "business"]
    income_monthly: float
    credit_score: int
    relationship_years: float
    products_held: list[str]  # stored as JSON in SQLite
    rm_assigned: str
    last_contact_date: date | None


class Transaction(BaseModel):
    """A single account transaction."""

    id: int
    customer_id: str
    date: date
    type: Literal["credit", "debit"]
    amount: float
    category: str  # salary, emi, shopping, utility, transfer, insurance
    description: str


class Loan(BaseModel):
    """A loan held by a customer."""

    id: int
    customer_id: str
    loan_type: Literal["personal", "home", "auto", "education"]
    principal: float
    outstanding: float
    emi: float
    tenure_months: int
    months_remaining: int
    status: Literal["active", "closed", "npa"]
    start_date: date
    close_date: date | None


class Interaction(BaseModel):
    """A recorded RM-customer interaction."""

    id: int
    customer_id: str
    date: date
    channel: Literal["whatsapp", "call", "branch", "email"]
    topic: str
    outcome: Literal[
        "interested", "not_interested", "callback", "converted", "no_response"
    ]


class Product(BaseModel):
    """A bank product with its eligibility rules."""

    id: str
    name: str
    min_income: float
    min_credit_score: int
    min_relationship_months: int
    max_emi_burden_ratio: float
    eligible_employment_types: list[str]


class TransactionSummary(BaseModel):
    """Derived 12-month transaction insights for a customer."""

    customer_id: str
    avg_monthly_salary: float
    emi_burden_ratio: float
    top_spending_categories: list[str]
    months_since_last_credit: int
    income_trend: Literal["growing", "stable", "declining"]


class ScoredCustomer(BaseModel):
    """A customer with a computed propensity score."""

    customer: Customer
    propensity_score: int
    score_breakdown: dict[str, int]
    score_explanation: str
    top_product_recommendation: str


class OutreachMessage(BaseModel):
    """A generated personalized WhatsApp outreach message."""

    customer_id: str
    customer_name: str
    product: str
    message: str
    message_tone: str
    personalization_hooks: list[str]
