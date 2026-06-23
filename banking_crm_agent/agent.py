
"""Root orchestrator agent for the Banking CRM.

Defines `root_agent`, an LlmAgent (Gemini 2.5 Pro) that coordinates three
specialist sub-agents — each wrapped as an AgentTool — to find high-propensity
customers and generate personalized WhatsApp outreach. `adk web` discovers this
agent via the package's `root_agent` export.
"""
from google.adk.agents import LlmAgent
from google.adk.tools.agent_tool import AgentTool

import config
from banking_crm_agent.sub_agents.data_agent import data_agent
from banking_crm_agent.sub_agents.message_agent import message_agent
from banking_crm_agent.sub_agents.scoring_agent import scoring_agent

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
    model=config.get_litellm_model(config.ORCHESTRATOR_MODEL),
    description="Banking CRM AI orchestrator that helps Relationship Managers find "
                "high-propensity customers and generate personalized WhatsApp outreach.",
    instruction=SYSTEM_INSTRUCTION,
    tools=[
        AgentTool(agent=data_agent),
        AgentTool(agent=scoring_agent),
        AgentTool(agent=message_agent),
    ],
)
