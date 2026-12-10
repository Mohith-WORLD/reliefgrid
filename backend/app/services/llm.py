from typing import Optional
import asyncio
import logging
from typing import Tuple

from app.config import get_settings

logger = logging.getLogger(__name__)


def generate_agent_reasoning(
    agent_name: str,
    context_prompt: str,
    deterministic_summary: str,
) -> Tuple[str, str]:
    """
    Synchronous Gemini API reasoning helper with deterministic fallback.
    """
    settings = get_settings()
    if not settings.has_gemini_key:
        return deterministic_summary, "DETERMINISTIC_FALLBACK"

    try:
        from google import genai

        client = genai.Client(api_key=settings.gemini_api_key.strip())
        prompt = (
            f"You are the {agent_name} inside RELIEFGRID, an emergency supply logistics swarm "
            f"coordinating flood relief across Hyderabad, Telangana.\n"
            f"Summarize the verified operational decision concisely in 2-3 factual sentences. "
            f"Only cite numbers present in the Verified Execution Result. "
            f"Never claim simulated telemetry is live or routes are guaranteed safe.\n\n"
            f"Operational Context:\n{context_prompt}\n\n"
            f"Verified Execution Result:\n{deterministic_summary}"
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
        )
        text = (getattr(response, "text", None) or "").strip()
        if text:
            return text, "LLM_GEMINI"
    except Exception as exc:
        logger.warning("Gemini API fallback for %s (%s): %s", agent_name, type(exc).__name__, exc)
        return (
            f"{deterministic_summary} [Gemini fallback: {type(exc).__name__}]",
            "DETERMINISTIC_FALLBACK",
        )

    return deterministic_summary, "DETERMINISTIC_FALLBACK"


async def agenerate_agent_reasoning(
    agent_name: str,
    context_prompt: str,
    deterministic_summary: str,
    timeout_seconds: Optional[float] = None,
) -> Tuple[str, str]:
    """
    Non-blocking async Gemini reasoning call so the FastAPI event loop and WebSocket
    heartbeat never stall during multi-agent orchestration.
    """
    settings = get_settings()
    if not settings.has_gemini_key:
        return deterministic_summary, "DETERMINISTIC_FALLBACK"

    effective_timeout = timeout_seconds if timeout_seconds is not None else settings.llm_timeout_seconds
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(
                generate_agent_reasoning,
                agent_name,
                context_prompt,
                deterministic_summary,
            ),
            timeout=effective_timeout,
        )
    except Exception as exc:
        logger.warning("Async Gemini timeout/fallback for %s (%s)", agent_name, type(exc).__name__)
        return (
            f"{deterministic_summary} [Gemini fallback: {type(exc).__name__}]",
            "DETERMINISTIC_FALLBACK",
        )


def current_llm_mode_label() -> str:
    settings = get_settings()
    return (
        f"GEMINI ({settings.gemini_model}) + DETERMINISTIC FALLBACK"
        if settings.has_gemini_key
        else "DETERMINISTIC FALLBACK (No GEMINI_API_KEY)"
    )
