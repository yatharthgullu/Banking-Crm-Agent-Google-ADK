"""ScoringAgent — specialist for propensity scoring and product matching."""
from google.adk.agents import LlmAgent

import config
from banking_crm_agent.tools.recommendations import get_product_recommendations
from banking_crm_agent.tools.scoring import (
    calculate_propensity_score,
    score_customers_batch,
)

scoring_agent = LlmAgent(
    name="scoring_agent",
    model=config.get_litellm_model(config.SUB_AGENT_MODEL),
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
