"""Deterministic synthetic data generator for the Banking CRM.

Populates the SQLite database with ~200 customers, ~2,400 transactions, ~180
loans, ~600 interactions, and 5 products. Uses `random.seed(42)` and a seeded
Faker instance so the dataset is identical across machines. Idempotent: if the
customers table is already populated, seeding is skipped.

CLI:
    python -m src.database.seed
"""
import json
import random
from datetime import date, timedelta

from faker import Faker

from src.database.connection import execute_query, get_connection, init_db

CITIES = [
    "Mumbai", "Delhi", "Bengaluru", "Hyderabad",
    "Chennai", "Pune", "Kolkata", "Ahmedabad",
]

PRODUCTS = [
    {"id": "personal_loan", "name": "Personal Loan", "min_income": 25000,
     "min_credit_score": 650, "min_relationship_months": 6, "max_emi_burden_ratio": 0.55,
     "eligible_employment_types": ["salaried", "self_employed"]},
    {"id": "home_loan", "name": "Home Loan", "min_income": 50000,
     "min_credit_score": 700, "min_relationship_months": 12, "max_emi_burden_ratio": 0.60,
     "eligible_employment_types": ["salaried", "self_employed", "business"]},
    {"id": "mutual_fund_sip", "name": "Mutual Fund SIP", "min_income": 30000,
     "min_credit_score": 0, "min_relationship_months": 3, "max_emi_burden_ratio": 1.0,
     "eligible_employment_types": ["salaried", "self_employed", "business"]},
    {"id": "credit_card_upgrade", "name": "Credit Card Upgrade", "min_income": 40000,
     "min_credit_score": 700, "min_relationship_months": 6, "max_emi_burden_ratio": 0.70,
     "eligible_employment_types": ["salaried", "self_employed"]},
    {"id": "fixed_deposit", "name": "Fixed Deposit", "min_income": 20000,
     "min_credit_score": 0, "min_relationship_months": 1, "max_emi_burden_ratio": 1.0,
     "eligible_employment_types": ["salaried", "self_employed", "business"]},
]

PRODUCT_IDS = [p["id"] for p in PRODUCTS]
RM_NAMES = ["Priya Sharma", "Rohan Verma", "Anita Desai", "Karan Singh", "Meera Iyer"]
SPEND_CATEGORIES = ["shopping", "utility", "transfer", "insurance"]
TODAY = date(2026, 6, 23)


def _already_seeded() -> bool:
    """Return True if the customers table already has rows."""
    rows = execute_query("SELECT COUNT(*) AS n FROM customers")
    return bool(rows) and rows[0]["n"] > 0


def run_seed() -> None:
    """Seed the database deterministically. Skips if already populated."""
    init_db()
    if _already_seeded():
        return

    random.seed(42)
    fake = Faker("en_IN")
    Faker.seed(42)

    conn = get_connection()
    cur = conn.cursor()

    # Products
    for p in PRODUCTS:
        cur.execute(
            "INSERT INTO products (id, name, min_income, min_credit_score, "
            "min_relationship_months, max_emi_burden_ratio, eligible_employment_types) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (p["id"], p["name"], p["min_income"], p["min_credit_score"],
             p["min_relationship_months"], p["max_emi_burden_ratio"],
             json.dumps(p["eligible_employment_types"])),
        )

    tx_id = 0
    loan_id = 0
    inter_id = 0

    for i in range(200):
        cid = f"cust_{i:04d}"
        name = fake.name()
        age = random.randint(23, 62)

        roll = random.random()
        if roll < 0.60:
            employment = "salaried"
        elif roll < 0.85:
            employment = "self_employed"
        else:
            employment = "business"

        # Log-normal income, median ~65000
        income = round(random.lognormvariate(11.082, 0.45), -2)
        income = max(15000.0, min(income, 600000.0))

        credit = int(max(550, min(850, random.gauss(700, 60))))
        relationship_years = round(random.uniform(0.2, 12.0), 1)
        rm = random.choice(RM_NAMES)

        # Products held: 0-3 random products
        held = random.sample(PRODUCT_IDS, k=random.randint(0, 3))

        last_contact_days = random.choice([5, 12, 20, 30, 47, 60, 90, 120])
        last_contact = (TODAY - timedelta(days=last_contact_days)).isoformat()

        cur.execute(
            "INSERT INTO customers (id, name, age, city, employment_type, "
            "income_monthly, credit_score, relationship_years, products_held, "
            "rm_assigned, last_contact_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cid, name, age, random.choice(CITIES), employment, income, credit,
             relationship_years, json.dumps(held), rm, last_contact),
        )

        # Transactions: 12 months of salary credits + 3-8 debits/month
        income_trend = random.choice(["growing", "stable", "stable", "declining"])
        for m in range(12):
            month_date = TODAY.replace(day=1) - timedelta(days=30 * (11 - m))
            salary_date = month_date.replace(day=1)
            drift = 1.0 + (m - 6) * (0.01 if income_trend == "growing"
                                     else -0.01 if income_trend == "declining" else 0.0)
            credit_amt = round(income * drift, 2)
            tx_id += 1
            cur.execute(
                "INSERT INTO transactions (customer_id, date, type, amount, category, "
                "description) VALUES (?, ?, ?, ?, ?, ?)",
                (cid, salary_date.isoformat(), "credit", credit_amt, "salary",
                 "Monthly salary credit"),
            )
            for _ in range(random.randint(3, 8)):
                day = random.randint(2, 28)
                debit_date = month_date.replace(day=day)
                cat = random.choice(SPEND_CATEGORIES)
                amt = round(random.uniform(500, income * 0.4), 2)
                tx_id += 1
                cur.execute(
                    "INSERT INTO transactions (customer_id, date, type, amount, "
                    "category, description) VALUES (?, ?, ?, ?, ?, ?)",
                    (cid, debit_date.isoformat(), "debit", amt, cat, f"{cat} payment"),
                )

        # Loans: ~90% of customers have at least one
        if random.random() < 0.90:
            n_loans = random.choices([1, 2], weights=[0.8, 0.2])[0]
            for _ in range(n_loans):
                loan_id += 1
                ltype = random.choice(["personal", "home", "auto", "education"])
                principal = round(random.uniform(100000, 3000000), -3)
                tenure = random.choice([12, 24, 36, 48, 60, 84, 120])
                emi = round(principal / tenure * 1.12, 2)

                status_roll = random.random()
                if status_roll < 0.05:
                    status = "npa"
                elif status_roll < 0.45:
                    status = "closed"
                else:
                    status = "active"

                if status == "closed":
                    months_remaining = 0
                    outstanding = 0.0
                    start = TODAY - timedelta(days=random.randint(400, 2000))
                    close = start + timedelta(days=tenure * 30)
                    close_date = close.isoformat()
                else:
                    months_remaining = random.randint(1, tenure)
                    outstanding = round(emi * months_remaining, 2)
                    start = TODAY - timedelta(days=(tenure - months_remaining) * 30)
                    close_date = None

                cur.execute(
                    "INSERT INTO loans (customer_id, loan_type, principal, outstanding, "
                    "emi, tenure_months, months_remaining, status, start_date, close_date) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (cid, ltype, principal, outstanding, emi, tenure, months_remaining,
                     status, start.isoformat(), close_date),
                )

        # Interactions: avg ~3 over 18 months
        for _ in range(random.randint(1, 5)):
            inter_id += 1
            days_ago = random.randint(1, 540)
            idate = (TODAY - timedelta(days=days_ago)).isoformat()
            cur.execute(
                "INSERT INTO interactions (customer_id, date, channel, topic, outcome) "
                "VALUES (?, ?, ?, ?, ?)",
                (cid, idate,
                 random.choice(["whatsapp", "call", "branch", "email"]),
                 random.choice(["loan offer", "account review", "product pitch",
                                "service request", "investment advice"]),
                 random.choice(["interested", "not_interested", "callback",
                                "converted", "no_response"])),
            )

    conn.commit()
    conn.close()


if __name__ == "__main__":
    run_seed()
    counts = {
        t: execute_query(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"]
        for t in ["customers", "transactions", "loans", "interactions", "products"]
    }
    print("Seed complete:", counts)
