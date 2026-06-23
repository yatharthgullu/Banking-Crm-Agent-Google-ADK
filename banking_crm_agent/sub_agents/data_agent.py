"""DataRetrievalAgent — specialist for querying the customer database."""
from google.adk.agents import LlmAgent

import config
from banking_crm_agent.tools.data_retrieval import (
    get_transaction_summary,
    query_customers,
)

data_agent = LlmAgent(
    name="data_retrieval_agent",
    model=config.get_litellm_model(config.SUB_AGENT_MODEL),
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
