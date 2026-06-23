# Claude Code Prompt — Agentic Banking CRM using Google ADK

## Your Task

Build a complete **Agentic AI system** for a Banking CRM using **Google Agent Development Kit (ADK)**.
A Relationship Manager (RM) types natural language queries; the multi-agent system reasons,
calls tools, and returns ranked customer lists with personalized WhatsApp outreach messages.

Implement **everything** below — database, tools, agents, ADK web UI, Streamlit UI,
tests, and README — as a clean GitHub-ready repository.

---

## Tech Stack

- **Python 3.11+**
- **google-adk** — agent framework (LlmAgent, AgentTool, Runner)
- **google-generativeai** — Gemini API for message generation tool
- **Gemini 2.5 Pro** — orchestrator reasoning model
- **Gemini 2.5 Flash** — sub-agent and message generation model
- **SQLite** — mock database (`banking_crm.db` at project root)
- **Pydantic v2** — data models and validation
- **Streamlit** — secondary demo UI (ADK web is primary)
- **faker** — synthetic data generation
- **pytest** — tests

---

## Repository Structure (create exactly this)

```
banking-crm-agent/
├── banking_crm_agent/              ← ADK agent package (adk web looks here)
│   ├── __init__.py                 ← exports root_agent
│   ├── agent.py                    ← defines root_agent (LlmAgent orchestrator)
│   ├── sub_agents/
│   │   ├── __init__.py
│   │   ├── data_agent.py           ← DataRetrievalAgent
│   │   ├── scoring_agent.py        ← ScoringAgent
│   │   └── message_agent.py        ← MessageGenerationAgent
│   └── tools/
│       ├── __init__.py
│       ├── data_retrieval.py       ← query_customers, get_transaction_summary
│       ├── scoring.py              ← calculate_propensity_score, score_customers_batch
│       ├── recommendations.py      ← get_product_recommendations
│       └── message_generator.py    ← generate_whatsapp_message
├── src/
│   └── database/
│       ├── models.py               ← Pydantic v2 models
│       ├── seed.py                 ← synthetic data generator
│       └── connection.py           ← SQLite helpers
├── config.py                       ← env config
├── main.py                         ← CLI entry point using ADK Runner
├── ui/
│   └── app.py                      ← Streamlit UI (uses ADK Runner)
├── tests/
│   ├── test_tools.py
│   └── test_agent.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Environment Variables

`.env.example`:
```
GOOGLE_API_KEY=your_gemini_api_key_here
DB_PATH=banking_crm.db
PROPENSITY_THRESHOLD=65
TOP_N_CUSTOMERS=10
ORCHESTRATOR_MODEL=gemini-2.5-pro
SUB_AGENT_MODEL=gemini-2.5-flash
MESSAGE_MODEL=gemini-2.5-flash
```

`config.py` must load all variables via `python-dotenv`.

---

## Database Layer

### `src/database/models.py`

Define these Pydantic v2 models:

```python
from pydantic import BaseModel
from datetime import date
from typing import Literal

class Customer(BaseModel):
    id: str
    name: str
    age: int
    city: str
    employment_type: Literal["salaried", "self_employed", "business"]
    income_monthly: float
    credit_score: int
    relationship_years: float
    products_held: list[str]        # stored as JSON in SQLite
    rm_assigned: str
    last_contact_date: date | None

class Transaction(BaseModel):
    id: int
    customer_id: str
    date: date
    type: Literal["credit", "debit"]
    amount: float
    category: str                   # salary, emi, shopping, utility, transfer, insurance
    description: str

class Loan(BaseModel):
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
    id: int
    customer_id: str
    date: date
    channel: Literal["whatsapp", "call", "branch", "email"]
    topic: str
    outcome: Literal["interested", "not_interested", "callback", "converted", "no_response"]

class Product(BaseModel):
    id: str
    name: str
    min_income: float
    min_credit_score: int
    min_relationship_months: int
    max_emi_burden_ratio: float
    eligible_employment_types: list[str]

class TransactionSummary(BaseModel):
    customer_id: str
    avg_monthly_salary: float
    emi_burden_ratio: float
    top_spending_categories: list[str]
    months_since_last_credit: int
    income_trend: Literal["growing", "stable", "declining"]

class ScoredCustomer(BaseModel):
    customer: Customer
    propensity_score: int
    score_breakdown: dict[str, int]
    score_explanation: str
    top_product_recommendation: str

class OutreachMessage(BaseModel):
    customer_id: str
    customer_name: str
    product: str
    message: str
    message_tone: str
    personalization_hooks: list[str]
```

### `src/database/connection.py`

```python
def get_connection() -> sqlite3.Connection:
    """Return SQLite connection with row_factory = sqlite3.Row."""

def init_db() -> None:
    """Create all 5 tables if they don't exist."""

def execute_query(sql: str, params: tuple = ()) -> list[dict]:
    """Execute a SQL query and return results as list of dicts."""
```

### SQLite Schema (create in `init_db()`):

```sql
CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    age INTEGER,
    city TEXT,
    employment_type TEXT,
    income_monthly REAL,
    credit_score INTEGER,
    relationship_years REAL,
    products_held TEXT,
    rm_assigned TEXT,
    last_contact_date TEXT
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT REFERENCES customers(id),
    date TEXT, type TEXT, amount REAL, category TEXT, description TEXT
);

CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT REFERENCES customers(id),
    loan_type TEXT, principal REAL, outstanding REAL, emi REAL,
    tenure_months INTEGER, months_remaining INTEGER,
    status TEXT, start_date TEXT, close_date TEXT
);

CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT REFERENCES customers(id),
    date TEXT, channel TEXT, topic TEXT, outcome TEXT
);

CREATE TABLE IF NOT EXISTS products (
    id TEXT PRIMARY KEY,
    name TEXT, min_income REAL, min_credit_score INTEGER,
    min_relationship_months INTEGER, max_emi_burden_ratio REAL,
    eligible_employment_types TEXT
);
```

### `src/database/seed.py`

Generate realistic synthetic data using `faker` with `locale='en_IN'`. Use `random.seed(42)` for determinism.

- **200 customers** — cities: Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Pune, Kolkata, Ahmedabad
- Employment: 60% salaried, 25% self_employed, 15% business
- Income: log-normal, median ₹65,000/month
- Credit scores: normal distribution, mean=700, std=60, clamped [550, 850]
- **~2,400 transactions** — salary credit on 1st each month, 3-8 debits/month
- **~180 loans** — 90% of customers have at least one loan (mix active/closed)
- **~600 interactions** — avg 3 per customer over 18 months
- **5 products** seeded:

```python
PRODUCTS = [
    {"id": "personal_loan",       "name": "Personal Loan",        "min_income": 25000,
     "min_credit_score": 650,  "min_relationship_months": 6,   "max_emi_burden_ratio": 0.55,
     "eligible_employment_types": ["salaried", "self_employed"]},

    {"id": "home_loan",           "name": "Home Loan",            "min_income": 50000,
     "min_credit_score": 700,  "min_relationship_months": 12,  "max_emi_burden_ratio": 0.60,
     "eligible_employment_types": ["salaried", "self_employed", "business"]},

    {"id": "mutual_fund_sip",     "name": "Mutual Fund SIP",      "min_income": 30000,
     "min_credit_score": 0,    "min_relationship_months": 3,   "max_emi_burden_ratio": 1.0,
     "eligible_employment_types": ["salaried", "self_employed", "business"]},

    {"id": "credit_card_upgrade", "name": "Credit Card Upgrade",  "min_income": 40000,
     "min_credit_score": 700,  "min_relationship_months": 6,   "max_emi_burden_ratio": 0.70,
     "eligible_employment_types": ["salaried", "self_employed"]},

    {"id": "fixed_deposit",       "name": "Fixed Deposit",        "min_income": 20000,
     "min_credit_score": 0,    "min_relationship_months": 1,   "max_emi_burden_ratio": 1.0,
     "eligible_employment_types": ["salaried", "self_employed", "business"]},
]
```

Seed script is **idempotent** — skip if data already exists.
CLI: `python -m src.database.seed`

---

## Tools Layer

### CRITICAL ADK RULE FOR ALL TOOLS:
- Every tool function **must return `dict`** (not Pydantic models) — ADK serializes tool
  outputs as JSON to pass back to the LLM.
- Use **Google-style docstrings** — ADK reads the docstring to describe the tool to the LLM.
- No exceptions should escape — catch all errors and return `{"error": "...", "data": []}`.
- Every parameter must have a type annotation and inline description in the docstring Args section.

---

### `banking_crm_agent/tools/data_retrieval.py`

```python
def query_customers(
    min_income: float = None,
    max_income: float = None,
    min_credit_score: int = None,
    city: str = None,
    employment_type: str = None,
    has_product: str = None,
    missing_product: str = None,
    min_relationship_years: float = None,
    no_active_personal_loan: bool = False,
    not_contacted_in_days: int = None,
    limit: int = 100
) -> dict:
    """Query the customer database with flexible filters.

    Use this tool to retrieve a list of customers matching given criteria.
    Always call this first before scoring or generating messages.

    Args:
        min_income: Minimum monthly income in INR (e.g. 50000 for ₹50k+).
        max_income: Maximum monthly income in INR.
        min_credit_score: Minimum CIBIL credit score (300-900).
        city: Filter by city name (e.g. "Mumbai", "Delhi").
        employment_type: One of "salaried", "self_employed", "business".
        has_product: Return only customers who hold this product ID.
        missing_product: Return only customers who do NOT hold this product ID.
        min_relationship_years: Minimum years the customer has banked with us.
        no_active_personal_loan: If True, exclude customers with active personal loans.
        not_contacted_in_days: Return customers not contacted for this many days.
        limit: Maximum number of customers to return (default 100).

    Returns:
        dict with keys:
          - customers: list of customer dicts
          - count: total number of results
          - filters_applied: summary of what filters were used
    """
```

```python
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
```

---

### `banking_crm_agent/tools/scoring.py`

```python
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
```

```python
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
```

---

### `banking_crm_agent/tools/recommendations.py`

```python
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
```

---

### `banking_crm_agent/tools/message_generator.py`

```python
def generate_whatsapp_message(
    customer_id: str,
    product: str,
    rm_name: str = "Your Relationship Manager"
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
```

**Implementation detail for `generate_whatsapp_message`:**

```python
import google.generativeai as genai
import config

def generate_whatsapp_message(customer_id: str, product: str, rm_name: str = "Your Relationship Manager") -> dict:
    # 1. Fetch customer, transaction summary, loan history from SQLite
    # 2. Build context string with all relevant details
    # 3. Call Gemini API directly:

    genai.configure(api_key=config.GOOGLE_API_KEY)
    model = genai.GenerativeModel(config.MESSAGE_MODEL)

    prompt = f"""You are a warm, helpful Relationship Manager writing a WhatsApp message.

Customer Profile:
- Name: {customer['name']}, City: {customer['city']}
- Income: ₹{customer['income_monthly']:,.0f}/month, Credit Score: {customer['credit_score']}
- Banking relationship: {customer['relationship_years']} years
- Products held: {', '.join(customer['products_held'])}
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

    response = model.generate_content(prompt)
    message_text = response.text.strip()

    # 4. Detect tone and extract personalization hooks
    # 5. Return as dict matching OutreachMessage structure
```

---

## Google ADK Agent Architecture

### Overview

Use **3 sub-agents wrapped as AgentTools** under a single orchestrator:

```
CRMOrchestratorAgent (gemini-2.5-pro)
    ├── AgentTool → DataRetrievalAgent (gemini-2.5-flash)
    │     tools: [query_customers, get_transaction_summary]
    │
    ├── AgentTool → ScoringAgent (gemini-2.5-flash)
    │     tools: [calculate_propensity_score, score_customers_batch,
    │             get_product_recommendations]
    │
    └── AgentTool → MessageGenerationAgent (gemini-2.5-flash)
          tools: [generate_whatsapp_message]
```

---

### `banking_crm_agent/sub_agents/data_agent.py`

```python
from google.adk.agents import LlmAgent
from banking_crm_agent.tools.data_retrieval import query_customers, get_transaction_summary
import config

data_agent = LlmAgent(
    name="data_retrieval_agent",
    model=config.SUB_AGENT_MODEL,
    description=(
        "Specialist agent for querying the banking CRM customer database. "
        "Use this agent to find customers matching specific criteria such as "
        "income range, credit score, city, products held, loan status, or "
        "days since last contact."
    ),
    instruction="""You are a database specialist for a banking CRM system.

Your job is to query the customer database and return matching customer records.

RULES:
- Always use query_customers to find candidates based on the given criteria.
- Use get_transaction_summary when additional spending/income insights are needed.
- Return the complete list of matching customers with all their details.
- If no customers match, say so clearly and suggest relaxing the filters.
- Never invent or modify customer data — only return what the database returns.
""",
    tools=[query_customers, get_transaction_summary],
)
```

---

### `banking_crm_agent/sub_agents/scoring_agent.py`

```python
from google.adk.agents import LlmAgent
from banking_crm_agent.tools.scoring import calculate_propensity_score, score_customers_batch
from banking_crm_agent.tools.recommendations import get_product_recommendations
import config

scoring_agent = LlmAgent(
    name="scoring_agent",
    model=config.SUB_AGENT_MODEL,
    description=(
        "Specialist agent for scoring customers on conversion propensity and "
        "recommending the most suitable banking products. Provide a list of "
        "customer IDs and this agent returns them ranked by likelihood to convert."
    ),
    instruction="""You are a customer scoring specialist for a banking CRM.

Your job is to score customers for conversion propensity and recommend products.

RULES:
- Use score_customers_batch when scoring multiple customers (always prefer batch).
- Use calculate_propensity_score for a single customer deep-dive.
- Use get_product_recommendations to confirm product eligibility.
- Always return customers sorted by score descending.
- Explain the top reason for each customer's score in plain language.
- Flag any customer with an NPA loan as disqualified.
""",
    tools=[calculate_propensity_score, score_customers_batch, get_product_recommendations],
)
```

---

### `banking_crm_agent/sub_agents/message_agent.py`

```python
from google.adk.agents import LlmAgent
from banking_crm_agent.tools.message_generator import generate_whatsapp_message
import config

message_agent = LlmAgent(
    name="message_generation_agent",
    model=config.SUB_AGENT_MODEL,
    description=(
        "Specialist agent for generating personalized WhatsApp outreach messages. "
        "Provide customer IDs and a product name; this agent returns ready-to-send "
        "personalized messages for each customer."
    ),
    instruction="""You are a personalized outreach specialist for a banking CRM.

Your job is to generate genuine, personalized WhatsApp messages for high-propensity customers.

RULES:
- Call generate_whatsapp_message for each customer individually.
- Always pass the product that matches the customer's top recommendation.
- Never reuse the same message for two customers — every message must be unique.
- Present each message clearly labeled with the customer name and score.
- If a customer has a score below the threshold, do not generate a message for them.
""",
    tools=[generate_whatsapp_message],
)
```

---

### `banking_crm_agent/agent.py`

```python
from google.adk.agents import LlmAgent
from google.adk.tools.agent_tool import AgentTool
from banking_crm_agent.sub_agents.data_agent import data_agent
from banking_crm_agent.sub_agents.scoring_agent import scoring_agent
from banking_crm_agent.sub_agents.message_agent import message_agent
import config

SYSTEM_INSTRUCTION = f"""You are an expert Banking CRM AI assistant helping a Relationship
Manager (RM) identify high-value customers and generate personalized outreach.

You orchestrate three specialist agents:
- data_retrieval_agent: queries the customer database
- scoring_agent: scores customers by conversion propensity
- message_generation_agent: generates personalized WhatsApp messages

EXECUTION FLOW:
1. Parse the RM's request — identify target segment, scoring need, and whether messages are required.
2. ALWAYS call data_retrieval_agent first to get a candidate list.
3. Pass ALL returned customer IDs to scoring_agent — never pre-filter by intuition.
4. Only request messages for customers with propensity_score >= {config.PROPENSITY_THRESHOLD}.
5. Synthesize results into a clear, actionable response.

OUTPUT FORMAT:
- Start with: "Found X high-propensity customers out of Y candidates."
- Show a ranked table: Rank | Name | City | Score | Key Reason
- If messages were requested, show each message clearly under the customer's name.
- If fewer than 3 qualify, suggest broader filters to the RM.

CONSTRAINTS:
- Never hallucinate customer data. Only report what agents return.
- If an agent returns empty results, say so and suggest alternatives.
- Be concise — RMs are busy. Lead with the most actionable information.
"""

root_agent = LlmAgent(
    name="crm_orchestrator",
    model=config.ORCHESTRATOR_MODEL,
    description="Banking CRM AI orchestrator that helps Relationship Managers find "
                "high-propensity customers and generate personalized WhatsApp outreach.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        AgentTool(agent=data_agent),
        AgentTool(agent=scoring_agent),
        AgentTool(agent=message_agent),
    ],
)
```

### `banking_crm_agent/__init__.py`

```python
from banking_crm_agent.agent import root_agent

__all__ = ["root_agent"]
```

---

## Running the Agent

### Primary: ADK Web UI

```bash
# From project root (banking-crm-agent/)
adk web
# Opens http://localhost:8000
# Select "banking_crm_agent" from the dropdown and start chatting
```

### CLI: `main.py`

```python
"""CLI entry point for the Banking CRM Agent.

Usage:
    python main.py "Find customers for personal loan cross-sell"
    python main.py --interactive
"""
import asyncio
from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part
from banking_crm_agent.agent import root_agent


def run_query(query: str, user_id: str = "rm_cli") -> str:
    runner = InMemoryRunner(agent=root_agent)
    session = runner.session_service.create_session(
        app_name=root_agent.name,
        user_id=user_id
    )

    final_response = ""
    for event in runner.run(
        user_id=user_id,
        session_id=session.id,
        new_message=Content(parts=[Part(text=query)])
    ):
        if event.is_final_response():
            if event.content and event.content.parts:
                final_response = event.content.parts[0].text
    return final_response


if __name__ == "__main__":
    import sys
    if "--interactive" in sys.argv:
        print("Banking CRM Agent — Interactive Mode. Type 'exit' to quit.\n")
        user_id = "rm_interactive"
        runner = InMemoryRunner(agent=root_agent)
        session = runner.session_service.create_session(
            app_name=root_agent.name, user_id=user_id
        )
        while True:
            query = input("RM> ").strip()
            if query.lower() == "exit":
                break
            for event in runner.run(
                user_id=user_id,
                session_id=session.id,
                new_message=Content(parts=[Part(text=query)])
            ):
                if event.is_final_response() and event.content:
                    print(f"\nAgent: {event.content.parts[0].text}\n")
    else:
        query = " ".join(sys.argv[1:])
        print(run_query(query))
```

---

## Streamlit UI (`ui/app.py`)

Build a chat-style interface that uses the ADK Runner:

```python
import streamlit as st
from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part
from banking_crm_agent.agent import root_agent

st.set_page_config(page_title="Banking CRM — AI Assistant", layout="wide")

QUICK_QUERIES = [
    "Find high-value customers for personal loan cross-sell and generate WhatsApp messages for top 5",
    "Salaried customers earning above ₹70,000 with no mutual fund SIP — generate cross-sell messages",
    "Customers with personal loans more than 80% repaid — pitch top-up loan",
    "Customers not contacted in 45+ days with credit score above 700",
]
```

**Session state requirements:**
- `runner` — `InMemoryRunner` instance (created once, cached in session state)
- `session_id` — ADK session ID (persists across turns for multi-turn conversation)
- `messages` — chat history list `[{"role": "user"|"assistant", "content": str}]`

**Sidebar:**
- RM Name text input (default: "Priya Sharma")
- Quick Queries dropdown with the 4 use cases
- "Use this query" button
- "New Conversation" button (creates a fresh ADK session)

**Main chat area:**
- Display chat history (user right, agent left)
- Spinner: "Agent is thinking..." while running
- Collapsible "Agent Trace" expander showing intermediate agent calls

**Multi-turn support:** Reuse the same `session_id` across turns so the agent remembers
earlier results. "Now filter those to Mumbai only" must work as a follow-up.

---

## Demo Use Cases (implement and test all four)

### Use Case 1 — Personal Loan Conversion
```
"Find high-value customers likely to convert for a personal loan this month
and generate personalized WhatsApp messages for the top 5."
```
Flow: data_retrieval_agent → scoring_agent → message_generation_agent

### Use Case 2 — Investment Cross-Sell
```
"Which of my salaried customers earning above ₹70,000 have no mutual fund
or SIP product? Generate WhatsApp messages for the top 8."
```
Flow: data_retrieval_agent (missing_product filter) → scoring_agent → message_generation_agent

### Use Case 3 — Loan Renewal / Upsell
```
"Find customers whose personal loans are more than 80% repaid —
pitch them a top-up loan. Generate messages for top 5."
```
Flow: data_retrieval_agent (months_remaining condition) → scoring_agent → message_generation_agent

### Use Case 4 — Dormant Customer Reactivation
```
"Show me customers who haven't been contacted in over 45 days
with a credit score above 700."
```
Flow: data_retrieval_agent (not_contacted_in_days + min_credit_score) → scoring_agent
(no messages needed — ranked list only)

---

## Tests

### `tests/test_tools.py` (no API key needed — pure SQLite tests)

```python
import pytest
from src.database.seed import run_seed
from banking_crm_agent.tools.data_retrieval import query_customers, get_transaction_summary
from banking_crm_agent.tools.scoring import calculate_propensity_score, score_customers_batch
from banking_crm_agent.tools.recommendations import get_product_recommendations

@pytest.fixture(scope="session", autouse=True)
def seed_database():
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
    # Seed a customer with NPA loan, verify score = 0
    from src.database.connection import execute_query
    npa_customers = execute_query(
        "SELECT DISTINCT customer_id FROM loans WHERE status='npa'"
    )
    if npa_customers:
        result = calculate_propensity_score(npa_customers[0]["customer_id"])
        assert result["propensity_score"] == 0

def test_product_recommendations_all_eligible():
    customers = query_customers(limit=5)["customers"]
    result = get_product_recommendations(customers[0]["id"])
    for rec in result["recommendations"]:
        assert rec["match_score"] >= 0
```

### `tests/test_agent.py` (requires GOOGLE_API_KEY)

```python
import pytest
from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part
from banking_crm_agent.agent import root_agent

pytestmark = pytest.mark.live  # run with: pytest -m live

@pytest.fixture(scope="module")
def runner_and_session():
    runner = InMemoryRunner(agent=root_agent)
    session = runner.session_service.create_session(
        app_name=root_agent.name, user_id="test_rm"
    )
    return runner, session

def get_final_response(runner, session, query: str) -> str:
    for event in runner.run(
        user_id="test_rm",
        session_id=session.id,
        new_message=Content(parts=[Part(text=query)])
    ):
        if event.is_final_response() and event.content:
            return event.content.parts[0].text
    return ""

def test_agent_use_case_1(runner_and_session):
    runner, session = runner_and_session
    response = get_final_response(
        runner, session,
        "Find high-value customers for personal loan and generate messages for top 3"
    )
    assert response
    assert len(response) > 100

def test_agent_use_case_4_no_messages(runner_and_session):
    runner, session = runner_and_session
    session2 = runner.session_service.create_session(
        app_name=root_agent.name, user_id="test_rm_2"
    )
    response = get_final_response(
        runner, session2,
        "Show customers not contacted in 45 days with credit score above 700"
    )
    assert response
    assert "customer" in response.lower() or "found" in response.lower()
```

---

## `requirements.txt`

```
google-adk>=1.0.0
google-generativeai>=0.8.0
pydantic>=2.0.0
streamlit>=1.35.0
python-dotenv>=1.0.0
faker>=25.0.0
pytest>=8.0.0
rich>=13.0.0
```

---

## README.md

Write a complete README with these exact sections:

1. **Overview** — what the system does, who it's for
2. **Architecture Diagram** — ASCII diagram showing orchestrator → 3 sub-agents → tools → SQLite
3. **Execution Flow** — step-by-step numbered flow for Use Case 1
4. **Agent Design** — table: Agent Name | Model | Responsibility | Tools
5. **Tool Design** — table: Tool | Agent | Purpose | Returns
6. **Key Design Decisions:**
   - Google ADK multi-agent over custom ReAct loop
   - `AgentTool` pattern (orchestrator calls sub-agents as tools)
   - Gemini 2.5 Pro for orchestration, Flash for sub-agents (cost vs quality)
   - Rule-based propensity scoring (interpretable, no training data needed)
   - Gemini API for message generation (template-free personalization)
7. **Trade-offs & Limitations**
8. **Setup & Run:**

```bash
git clone <repo>
cd banking-crm-agent
pip install -r requirements.txt
cp .env.example .env
# Add GOOGLE_API_KEY to .env

python -m src.database.seed       # populate 200 synthetic customers

# Primary UI (ADK web):
adk web                           # http://localhost:8000
                                  # Select "banking_crm_agent" from dropdown

# Streamlit UI (optional):
streamlit run ui/app.py           # http://localhost:8501

# CLI:
python main.py "Find customers for personal loan"
python main.py --interactive

# Tests:
pytest tests/test_tools.py -v                    # no API key needed
pytest tests/test_agent.py -v -m live            # requires GOOGLE_API_KEY
```

---

## Critical Implementation Rules

1. **ADK tool functions must return `dict`** — never return Pydantic models directly.
   Use `.model_dump()` to convert. ADK serializes tool outputs as JSON.

2. **Use Google-style docstrings** — ADK reads tool docstrings to describe tools to the LLM.
   The `Args:` section must describe every parameter clearly.

3. **`root_agent` must be importable from `banking_crm_agent`** — `adk web` discovers agents
   by importing the package and looking for `root_agent`.

4. **Never hardcode outputs** — every customer, score, and message must come from
   actual tool execution against the SQLite database.

5. **The seed script must be deterministic** — use `random.seed(42)` so the database
   is identical across all machines.

6. **Handle all tool errors gracefully** — return `{"error": "description", "customers": []}`
   instead of raising exceptions. The agent must handle tool errors without crashing.

7. **Multi-turn works via session reuse** — in Streamlit, never create a new session
   on each query. Reuse the same `session_id` so the agent remembers prior context.

8. **Code quality** — every file needs a module docstring, every function needs a
   Google-style docstring, all type annotations must be present. Evaluators read the code.

---

## What Success Looks Like

When running Use Case 1 via `adk web`, the agent should produce:

```
Found 11 high-propensity customers out of 47 candidates.

Rank | Name           | City      | Score | Key Reason
-----|----------------|-----------|-------|----------------------------------
  1  | Rahul Mehta    | Delhi     |  88   | Strong credit, closed loan, 5yr relationship
  2  | Priya Nair     | Bengaluru |  82   | Excellent credit (741), low EMI burden
  3  | Amit Sharma    | Mumbai    |  79   | Salaried, income growing, no active loans

--- WhatsApp Message for Rahul Mehta ---
Hi Rahul! 👋

Hope you're doing well in Delhi. It's been over 5 years since you first
banked with us — and we genuinely value that trust.

Since you recently closed your previous loan, you're now in a strong
position for a new Personal Loan of up to ₹8 lakhs at preferential rates.

Whether it's a home renovation, a family milestone, or just a financial
cushion — the timing couldn't be better.

Would you like me to walk you through the details? Happy to help anytime.

Warm regards,
Priya Sharma
Your Relationship Manager
```
