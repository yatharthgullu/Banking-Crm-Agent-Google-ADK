# Banking CRM — Agentic AI (Google ADK)

## 1. Overview



An **agentic AI system** for a Banking CRM, built on the **Google Agent Development Kit (ADK)**. A Relationship Manager (RM) types a natural-language request — *"Find high-value customers likely to convert for a personal loan and write WhatsApp messages for the top 5"* — and a multi-agent system reasons, calls tools against a SQLite database, scores customers on conversion propensity, and returns a ranked list with genuinely personalized WhatsApp outreach.

**Who it's for:** Relationship Managers at a retail bank who need to turn a vague targeting intent into an actionable, prioritized outreach list — without writing SQL or copy-pasting message templates.

## 2. Architecture Diagram
<img width="1060" height="770" alt="banking_crm_Adk" src="https://github.com/user-attachments/assets/51b97a31-d96c-47bf-8efc-c32fd2f1a8d4" />


```
                          ┌────────────────────────────────────────┐
            RM query  ──▶  │   CRMOrchestratorAgent (gemini-2.5-pro) │
                          │   parses intent · plans · synthesizes   │
                          └───────────────┬────────────────────────┘
                                          │  AgentTool calls
              ┌───────────────────────────┼───────────────────────────┐
              ▼                           ▼                           ▼
   ┌────────────────────┐    ┌────────────────────┐    ┌────────────────────────┐
   │ DataRetrievalAgent │    │   ScoringAgent     │    │ MessageGenerationAgent  │
   │  (gemini-2.5-flash)│    │ (gemini-2.5-flash) │    │   (gemini-2.5-flash)    │
   ├────────────────────┤    ├────────────────────┤    ├────────────────────────┤
   │ query_customers    │    │ calculate_propensity│   │ generate_whatsapp_      │
   │ get_transaction_   │    │ score_customers_    │   │   message  ──▶ Gemini API│
   │   summary          │    │   batch             │   │   (template-free)       │
   │                    │    │ get_product_        │   │                         │
   │                    │    │   recommendations   │   │                         │
   └─────────┬──────────┘    └─────────┬──────────┘    └────────────┬───────────┘
             │                         │                            │
             └─────────────────────────┴────────────────────────────┘
                                       ▼
                          ┌────────────────────────┐
                          │  SQLite: banking_crm.db │
                          │  customers · transactions│
                          │  loans · interactions ·  │
                          │  products  (200 / ~15.6k │
                          │  / ~215 / ~611 / 5)      │
                          └────────────────────────┘
```

## 3. Execution Flow (Use Case 1 — Personal Loan Conversion)

1. RM enters: *"Find high-value customers likely to convert for a personal loan and generate WhatsApp messages for the top 5."*
2. **Orchestrator** parses intent → segment = high-value, scoring required, messages required.
3. Orchestrator calls **DataRetrievalAgent** → `query_customers(missing_product="personal_loan", ...)` returns a candidate list.
4. Orchestrator passes **all** returned IDs to **ScoringAgent** → `score_customers_batch([...])` returns customers ranked by propensity (0–100), NPA customers forced to 0.
5. Orchestrator filters to `propensity_score >= 65` (threshold), takes the top 5.
6. Orchestrator calls **MessageGenerationAgent** → `generate_whatsapp_message(customer_id, "personal_loan", rm_name)` per customer; each calls the Gemini API directly with full customer context.
7. Orchestrator synthesizes a ranked table + the personalized messages and returns it to the RM.

## 4. Agent Design

| Agent Name | Model | Responsibility | Tools |
|---|---|---|---|
| `crm_orchestrator` | gemini-2.5-pro | Parse RM intent, plan the call sequence, synthesize final output | 3 AgentTools (the sub-agents below) |
| `data_retrieval_agent` | gemini-2.5-flash | Find candidate customers matching criteria | `query_customers`, `get_transaction_summary` |
| `scoring_agent` | gemini-2.5-flash | Score conversion propensity, recommend products | `calculate_propensity_score`, `score_customers_batch`, `get_product_recommendations` |
| `message_generation_agent` | gemini-2.5-flash | Generate personalized WhatsApp outreach | `generate_whatsapp_message` |

## 5. Tool Design

| Tool | Agent | Purpose | Returns |
|---|---|---|---|
| `query_customers` | data | Flexible filtered customer search (income, credit, city, products, loan status, contact recency) | `{customers, count, filters_applied}` |
| `get_transaction_summary` | data | 12-month derived insights (avg salary, EMI burden, trend) | `{avg_monthly_salary, emi_burden_ratio, top_spending_categories, months_since_last_credit, income_trend}` |
| `calculate_propensity_score` | scoring | Rule-based 0–100 score over 5 weighted dimensions | `{propensity_score, score_breakdown, score_explanation, top_product_recommendation}` |
| `score_customers_batch` | scoring | Score & rank many customers at once | `{scored_customers, total_scored, above_threshold}` |
| `get_product_recommendations` | scoring | Match profile against product eligibility rules | `{recommendations: [{product_id, match_score, reason_codes, blockers}]}` |
| `generate_whatsapp_message` | message | Gemini-generated, template-free personalized message | `{message, message_tone, personalization_hooks}` |

## 6. Key Design Decisions

- **Google ADK multi-agent over a custom ReAct loop** — ADK gives session management, tool-call orchestration, tracing, and a web UI out of the box. We get a maintainable agent graph instead of hand-rolled prompt plumbing.
- **`AgentTool` pattern** — each specialist is an `LlmAgent` wrapped as a tool the orchestrator can call. This keeps each agent's prompt and toolset focused, and lets the orchestrator reason about *which* specialist to invoke rather than juggling every tool itself.
- **Gemini 2.5 Pro for orchestration, Flash for sub-agents** — orchestration needs strong multi-step planning (Pro); the sub-agents do narrow, well-scoped work where Flash is faster and cheaper at comparable quality.
- **Rule-based propensity scoring** — interpretable, needs no training data, and produces a transparent `score_breakdown` + `score_explanation` an RM (and a compliance reviewer) can trust. NPA loans hard-override the score to 0.
- **Gemini API for message generation** — every message is individually generated from real customer context, never assembled from templates, so outreach reads as genuine.

## 7. Trade-offs & Limitations

- **Synthetic data** — the database is faker-generated (seeded for determinism), not real customers; scoring weights are illustrative, not validated against conversion outcomes.
- **Rule-based scoring** doesn't learn — it can't capture interactions a trained model might (e.g. city × income effects).
- **Cost & latency** — Gemini 2.5 Pro orchestration plus per-customer message generation means top-N message runs incur N API calls.
- **No real WhatsApp delivery** — messages are generated, not sent; integrate a Business API to close the loop.
- **No auth / multi-tenant isolation** — all customers are visible regardless of `rm_assigned`; production would scope queries to the logged-in RM.

## 8. Setup & Run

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

### Demo Use Cases

1. **Personal Loan Conversion** — *"Find high-value customers likely to convert for a personal loan this month and generate personalized WhatsApp messages for the top 5."*
2. **Investment Cross-Sell** — *"Which of my salaried customers earning above ₹70,000 have no mutual fund or SIP product? Generate WhatsApp messages for the top 8."*
3. **Loan Renewal / Upsell** — *"Find customers whose personal loans are more than 80% repaid — pitch them a top-up loan. Generate messages for top 5."*
4. **Dormant Reactivation** — *"Show me customers who haven't been contacted in over 45 days with a credit score above 700."* (ranked list only, no messages)
