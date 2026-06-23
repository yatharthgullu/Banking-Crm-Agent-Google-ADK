"""MessageGenerationAgent — specialist for personalized WhatsApp outreach."""
from google.adk.agents import LlmAgent

import config
from banking_crm_agent.tools.message_generator import generate_whatsapp_message

message_agent = LlmAgent(
    name="message_generation_agent",
    model=config.get_litellm_model(config.SUB_AGENT_MODEL),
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
