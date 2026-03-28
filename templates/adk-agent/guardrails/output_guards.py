"""Output guardrails — run after every LLM call via after_model_callback."""
import re
import logging
from typing import Optional
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse

logger = logging.getLogger(__name__)

# ── Credential leak patterns ──────────────────────────────────────────────────
CREDENTIAL_PATTERNS = [
    r"(?i)(api[_-]?key|apikey|secret[_-]?key|access[_-]?token|password)\s*[:=]\s*['\"]?[A-Za-z0-9_\-\.]{16,}",
    r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}",
]
CREDENTIAL_RE = re.compile("|".join(CREDENTIAL_PATTERNS))

MAX_RESPONSE_CHARS = 8000


def output_safety_guardrail(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> Optional[LlmResponse]:
    """Redact credential leaks and cap response length."""
    if not llm_response.content or not llm_response.content.parts:
        return None

    modified = False
    for part in llm_response.content.parts:
        if not hasattr(part, "text") or not part.text:
            continue

        # Redact credentials
        if CREDENTIAL_RE.search(part.text):
            part.text = CREDENTIAL_RE.sub("[REDACTED]", part.text)
            modified = True
            logger.warning(
                "OUTPUT_CREDENTIAL_REDACTED",
                extra={"session_id": callback_context.state.get("session_id")},
            )

        # Cap length
        if len(part.text) > MAX_RESPONSE_CHARS:
            part.text = part.text[:MAX_RESPONSE_CHARS] + "\n\n[Response truncated]"
            modified = True

    return llm_response if modified else None
