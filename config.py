"""Environment configuration for the Banking CRM Agent.

Loads all settings from a `.env` file (or process environment) via python-dotenv
and exposes them as module-level constants used across the project.

Models are served through a LiteLLM (OpenAI-compatible) proxy rather than the
public Gemini API. ADK sub-agents are given fully-built `LiteLlm` model objects
via `get_litellm_model()`; the message-generation tool calls the same proxy
directly over the OpenAI SDK.
"""
import os

from dotenv import load_dotenv

load_dotenv()

# --- LiteLLM proxy credentials ---
LITELLM_API_KEY: str = os.getenv("LITELLM_API_KEY", "")
LITELLM_API_BASE: str = os.getenv("LITELLM_API_BASE", "")

# --- Application config ---
DB_PATH: str = os.getenv("DB_PATH", "banking_crm.db")
MAX_AGENT_ITERATIONS: int = int(os.getenv("MAX_AGENT_ITERATIONS", "15"))
PROPENSITY_THRESHOLD: int = int(os.getenv("PROPENSITY_THRESHOLD", "65"))
TOP_N_CUSTOMERS: int = int(os.getenv("TOP_N_CUSTOMERS", "10"))

# --- Model names as exposed by the proxy ---
ORCHESTRATOR_MODEL: str = os.getenv("ORCHESTRATOR_MODEL", "google/gemini-2.5-pro")
SUB_AGENT_MODEL: str = os.getenv("SUB_AGENT_MODEL", "google/gemini-2.5-flash")
MESSAGE_MODEL: str = os.getenv("MESSAGE_MODEL", "google/gemini-2.5-flash")


def get_litellm_model(model_name: str):
    """Build an ADK LiteLlm model bound to the configured proxy.

    LiteLLM routes OpenAI-compatible requests; prefixing the model name with
    ``openai/`` tells LiteLLM to treat the proxy as an OpenAI-style endpoint
    and forward the underlying model id (e.g. "google/gemini-2.5-pro") as-is.

    Args:
        model_name: The model id as exposed by the proxy
            (e.g. "google/gemini-2.5-pro").

    Returns:
        A configured `google.adk.models.lite_llm.LiteLlm` instance.
    """
    # The proxy embeds Gemini thought-signatures into tool-call IDs as
    # "call_xxx__thought__<base64>". When ADK sends that ID back on the next
    # turn (assistant tool_calls + tool result), Vertex rejects it with
    # INVALID_ARGUMENT. We sanitize IDs at the LiteLLM boundary so only the
    # clean "call_xxx" prefix is ever sent back.
    cls = _build_thought_safe_litellm()
    return cls(
        model=f"openai/{model_name}",
        api_key=LITELLM_API_KEY,
        api_base=LITELLM_API_BASE,
    )


def _strip_thought_id(call_id):
    """Return the tool-call ID with any '__thought__<sig>' suffix removed."""
    if isinstance(call_id, str) and "__thought__" in call_id:
        return call_id.split("__thought__", 1)[0]
    return call_id


def _build_thought_safe_litellm():
    """Define a LiteLlm subclass that sanitizes thought-signature tool IDs.

    Defined lazily so importing `config` never requires google-adk/litellm.
    """
    from google.adk.models.lite_llm import LiteLlm

    class _ThoughtSafeLiteLlm(LiteLlm):
        async def generate_content_async(self, llm_request, stream=False):
            # Inbound: strip thought-signature suffixes from any tool-call IDs
            # already in the conversation history before they are re-sent.
            for content in getattr(llm_request, "contents", None) or []:
                for part in getattr(content, "parts", None) or []:
                    fc = getattr(part, "function_call", None)
                    if fc is not None and getattr(fc, "id", None):
                        fc.id = _strip_thought_id(fc.id)
                    fr = getattr(part, "function_response", None)
                    if fr is not None and getattr(fr, "id", None):
                        fr.id = _strip_thought_id(fr.id)

            async for resp in super().generate_content_async(llm_request, stream):
                # Outbound: strip suffixes from freshly returned tool-call IDs.
                content = getattr(resp, "content", None)
                for part in (getattr(content, "parts", None) or []) if content else []:
                    fc = getattr(part, "function_call", None)
                    if fc is not None and getattr(fc, "id", None):
                        fc.id = _strip_thought_id(fc.id)
                yield resp

    return _ThoughtSafeLiteLlm
