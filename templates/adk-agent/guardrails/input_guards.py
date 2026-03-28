"""Input guardrails — run before every LLM call via before_model_callback."""
import re
import logging
from typing import Optional
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse, LlmRequest
from google.genai import types

logger = logging.getLogger(__name__)

# ── Policy violation patterns — customize for your use case ──────────────────
BLOCKED_PATTERNS = [
    r"(?i)(generate|write|create)\s+(malware|virus|exploit)",
    r"(?i)(hack|breach)\s+(into|the)\s+\w+",
]
BLOCKED_RE = re.compile("|".join(BLOCKED_PATTERNS)) if BLOCKED_PATTERNS else None

# ── PII detection ─────────────────────────────────────────────────────────────
PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"),
}


def _block(message: str) -> LlmResponse:
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[types.Part(text=message)],
        )
    )


def input_safety_guardrail(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> Optional[LlmResponse]:
    """Block policy violations and redact PII from user inputs."""
    user_text = ""
    for content in reversed(llm_request.contents or []):
        if content.role == "user":
            user_text = " ".join(
                p.text for p in (content.parts or []) if hasattr(p, "text")
            )
            break

    if not user_text:
        return None

    # Block policy violations
    if BLOCKED_RE and BLOCKED_RE.search(user_text):
        logger.warning(
            "INPUT_BLOCKED",
            extra={"session_id": callback_context.state.get("session_id"), "reason": "policy_violation"},
        )
        return _block(
            "I'm not able to help with that request. Please ask me something else."
        )

    # Redact PII
    redacted = user_text
    found_pii = []
    for pii_type, pattern in PII_PATTERNS.items():
        if pattern.search(redacted):
            found_pii.append(pii_type)
            redacted = pattern.sub(f"[REDACTED_{pii_type.upper()}]", redacted)

    if found_pii:
        logger.info("INPUT_PII_REDACTED", extra={"pii_types": found_pii})
        for content in reversed(llm_request.contents or []):
            if content.role == "user":
                for part in (content.parts or []):
                    if hasattr(part, "text"):
                        part.text = redacted
                break

    return None


def max_turns_guardrail(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
    max_turns: int = 20,
) -> Optional[LlmResponse]:
    """Cap conversation turns to prevent runaway agent loops."""
    turns = callback_context.state.get("_turn_count", 0) + 1
    callback_context.state["_turn_count"] = turns
    if turns > max_turns:
        logger.warning("INPUT_MAX_TURNS", extra={"turns": turns})
        return _block("This conversation has reached its maximum length. Please start a new session.")
    return None
