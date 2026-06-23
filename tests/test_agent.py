"""Live integration tests for the orchestrator (requires LiteLLM proxy creds).

Run with:
    pytest tests/test_agent.py -v -m live

Requires LITELLM_API_KEY and LITELLM_API_BASE to be configured (e.g. in .env).
"""
import asyncio

import pytest
from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part

from banking_crm_agent.agent import root_agent

pytestmark = pytest.mark.live  # run with: pytest -m live


async def _ask(query: str, user_id: str) -> str:
    """Create a session and run one query, returning the final response text."""
    runner = InMemoryRunner(agent=root_agent, app_name=root_agent.name)
    session = await runner.session_service.create_session(
        app_name=root_agent.name, user_id=user_id
    )
    final_response = ""
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session.id,
        new_message=Content(role="user", parts=[Part(text=query)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            final_response = event.content.parts[0].text or final_response
    return final_response


def get_final_response(query: str, user_id: str = "test_rm") -> str:
    return asyncio.run(_ask(query, user_id))


def test_agent_use_case_1():
    response = get_final_response(
        "Find high-value customers for personal loan and generate messages for top 3",
        user_id="test_rm_1",
    )
    assert response
    assert len(response) > 100


def test_agent_use_case_4_no_messages():
    response = get_final_response(
        "Show customers not contacted in 45 days with credit score above 700",
        user_id="test_rm_2",
    )
    assert response
    assert "customer" in response.lower() or "found" in response.lower()
