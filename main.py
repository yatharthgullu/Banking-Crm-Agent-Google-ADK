"""CLI entry point for the Banking CRM Agent.

Usage:
    python main.py "Find customers for personal loan cross-sell"
    python main.py --interactive
"""
import asyncio

from google.adk.runners import InMemoryRunner
from google.genai.types import Content, Part

from banking_crm_agent.agent import root_agent


async def _run_query_async(query: str, user_id: str) -> str:
    """Async core: create a session and stream the orchestrator's response.

    Session creation and the run loop share a single event loop so the
    in-memory session store stays consistent.

    Args:
        query: The RM's natural-language request.
        user_id: Identifier for the ADK session user.

    Returns:
        The agent's final response text.
    """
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
            final_response = event.content.parts[0].text
    return final_response


def run_query(query: str, user_id: str = "rm_cli") -> str:
    """Run a single query through the orchestrator and return the final text.

    Args:
        query: The RM's natural-language request.
        user_id: Identifier for the ADK session user.

    Returns:
        The agent's final response text.
    """
    return asyncio.run(_run_query_async(query, user_id))


if __name__ == "__main__":
    import sys

    if "--interactive" in sys.argv:
        print("Banking CRM Agent — Interactive Mode. Type 'exit' to quit.\n")
        while True:
            query = input("RM> ").strip()
            if query.lower() == "exit":
                break
            print(f"\nAgent: {run_query(query, user_id='rm_interactive')}\n")
    else:
        query = " ".join(sys.argv[1:])
        print(run_query(query))
