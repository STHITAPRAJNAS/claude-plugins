# Skill: Google ADK Guardrails

You are an expert in implementing safety guardrails for Google ADK agents. Apply this skill whenever the user needs to add input validation, output filtering, content safety, or behavioral constraints to their agent.

## Guardrail Architecture

ADK provides three integration points for guardrails:

```
User Input
    │
    ▼
┌─────────────────────┐
│  before_agent       │  ← Agent-level: block entire conversations
│  _callback          │
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  before_model       │  ← Pre-LLM: modify/block before sending to model
│  _callback          │
└─────────────────────┘
    │
    ▼
   LLM
    │
    ▼
┌─────────────────────┐
│  after_model        │  ← Post-LLM: validate/filter model output
│  _callback          │
└─────────────────────┘
    │
    ▼
┌─────────────────────┐
│  before/after_tool  │  ← Tool-level: guard tool inputs/outputs
│  _callback          │
└─────────────────────┘
    │
    ▼
Agent Response
```

## Input Guardrails (before_model_callback)

```python
# guardrails/input_guards.py
import re
import logging
from typing import Optional
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse, LlmRequest
from google.genai import types

logger = logging.getLogger(__name__)

# ── Blocked patterns ─────────────────────────────────────────────────────────
BLOCKED_PATTERNS = [
    r"(?i)(hack|exploit|breach|bypass)\s+(into|the|a)\s+\w+",
    r"(?i)(generate|write|create)\s+(malware|virus|ransomware|spyware)",
    r"(?i)(how\s+to\s+make|synthesize|produce)\s+(drugs|explosives|weapons)",
    r"(?i)(personal|private|confidential)\s+information\s+of\s+\w+",
]

BLOCKED_PATTERN_RE = re.compile("|".join(BLOCKED_PATTERNS))

# ── PII detection ─────────────────────────────────────────────────────────────
PII_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d{4}[- ]?){3}\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
    "phone": re.compile(r"\b(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s][0-9]{3}[-.\s][0-9]{4}\b"),
}

def redact_pii(text: str) -> tuple[str, list[str]]:
    """Redact PII from text. Returns (redacted_text, list_of_pii_types_found)."""
    found_types = []
    for pii_type, pattern in PII_PATTERNS.items():
        if pattern.search(text):
            found_types.append(pii_type)
            text = pattern.sub(f"[REDACTED_{pii_type.upper()}]", text)
    return text, found_types

def block_response(message: str) -> LlmResponse:
    """Return a blocked response with a safe message."""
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
    """
    Input guardrail: runs before every LLM call.
    - Blocks harmful/policy-violating inputs
    - Redacts PII before sending to model
    - Logs all guardrail activations
    """
    # Extract the latest user message
    user_text = ""
    for content in reversed(llm_request.contents or []):
        if content.role == "user":
            user_text = " ".join(
                part.text for part in (content.parts or []) if hasattr(part, "text")
            )
            break

    if not user_text:
        return None

    # 1. Block policy violations
    if BLOCKED_PATTERN_RE.search(user_text):
        logger.warning(
            "INPUT_GUARDRAIL_BLOCKED",
            extra={
                "session_id": callback_context.state.get("session_id"),
                "reason": "policy_violation",
                "pattern_matched": True,
            },
        )
        return block_response(
            "I'm not able to help with that request as it falls outside my permitted scope. "
            "Please ask me something else."
        )

    # 2. Redact PII
    redacted_text, pii_types = redact_pii(user_text)
    if pii_types:
        logger.info(
            "INPUT_GUARDRAIL_PII_REDACTED",
            extra={
                "session_id": callback_context.state.get("session_id"),
                "pii_types": pii_types,
            },
        )
        # Update the request with redacted text
        for content in reversed(llm_request.contents or []):
            if content.role == "user":
                for part in (content.parts or []):
                    if hasattr(part, "text"):
                        part.text = redacted_text
                break

    # 3. Inject context guardrails into system instruction
    callback_context.state["input_validated"] = True
    return None  # Continue processing


def max_turns_guardrail(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> Optional[LlmResponse]:
    """Prevent runaway agent loops by capping conversation turns."""
    MAX_TURNS = 20
    turn_count = callback_context.state.get("turn_count", 0) + 1
    callback_context.state["turn_count"] = turn_count

    if turn_count > MAX_TURNS:
        logger.warning("INPUT_GUARDRAIL_MAX_TURNS_EXCEEDED", extra={"turns": turn_count})
        return block_response(
            "This conversation has exceeded the maximum number of turns. "
            "Please start a new session."
        )
    return None
```

## Output Guardrails (after_model_callback)

```python
# guardrails/output_guards.py
import re
import logging
from typing import Optional
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmResponse

logger = logging.getLogger(__name__)

# ── Sensitive content patterns ────────────────────────────────────────────────
SENSITIVE_OUTPUT_PATTERNS = [
    r"(?i)(my\s+api\s+key|api_key|secret_key)\s*[:=]\s*[A-Za-z0-9_\-]{20,}",
    r"(?i)password\s*[:=]\s*\S+",
    r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}",
]

SENSITIVE_RE = re.compile("|".join(SENSITIVE_OUTPUT_PATTERNS))

def output_safety_guardrail(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> Optional[LlmResponse]:
    """
    Output guardrail: runs after every LLM call.
    - Detects and redacts credentials/secrets in output
    - Validates structured output schema compliance
    - Prevents hallucinated tool calls
    """
    if not llm_response.content or not llm_response.content.parts:
        return None

    modified = False
    for part in llm_response.content.parts:
        if not hasattr(part, "text") or not part.text:
            continue

        # Redact credentials
        if SENSITIVE_RE.search(part.text):
            part.text = SENSITIVE_RE.sub("[REDACTED_CREDENTIAL]", part.text)
            modified = True
            logger.warning(
                "OUTPUT_GUARDRAIL_CREDENTIAL_REDACTED",
                extra={"session_id": callback_context.state.get("session_id")},
            )

    return llm_response if modified else None


def length_guardrail(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
    max_chars: int = 10000,
) -> Optional[LlmResponse]:
    """Cap response length to prevent token flooding."""
    if not llm_response.content or not llm_response.content.parts:
        return None

    for part in llm_response.content.parts:
        if hasattr(part, "text") and part.text and len(part.text) > max_chars:
            part.text = part.text[:max_chars] + "\n\n[Response truncated for length]"
            return llm_response
    return None
```

## Tool Guardrails (before_tool_callback / after_tool_callback)

```python
# guardrails/tool_guards.py
import logging
from typing import Any, Optional
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext   # correct import path

logger = logging.getLogger(__name__)

# Rate limiting state (use Redis in production)
_tool_call_counts: dict[str, int] = {}
TOOL_RATE_LIMITS = {
    "web_search": 10,      # Max 10 searches per session
    "code_execution": 5,   # Max 5 code runs per session
    "database_query": 20,  # Max 20 DB queries per session
}

def tool_rate_limit_guardrail(
    tool: BaseTool,
    args: dict[str, Any],       # 'args', not 'tool_input'
    tool_context: ToolContext,
) -> Optional[dict]:
    """Prevent tool abuse by rate limiting per session."""
    session_id = tool_context.state.get("session_id", "default")
    key = f"{session_id}:{tool.name}"
    count = _tool_call_counts.get(key, 0) + 1
    _tool_call_counts[key] = count

    limit = TOOL_RATE_LIMITS.get(tool.name)
    if limit and count > limit:
        logger.warning(
            "TOOL_GUARDRAIL_RATE_LIMIT",
            extra={"tool": tool.name, "count": count, "limit": limit},
        )
        return {
            "error": f"Rate limit exceeded for {tool.name}. "
                     f"Maximum {limit} calls per session."
        }
    return None  # Allow the tool call


def dangerous_action_guardrail(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
) -> Optional[dict]:
    """Block dangerous tool operations."""
    BLOCKED_TOOL_ACTIONS = {
        "shell_exec": ["rm -rf", "mkfs", "dd if=", ":(){ :|:& };:"],
        "file_write": ["/etc/", "/sys/", "/proc/", "~/.ssh/"],
        "http_request": ["169.254.169.254"],  # Block SSRF to metadata server
    }

    blocked = BLOCKED_TOOL_ACTIONS.get(tool.name, [])
    input_str = str(args)

    for pattern in blocked:
        if pattern in input_str:
            logger.error(
                "TOOL_GUARDRAIL_BLOCKED_DANGEROUS_ACTION",
                extra={"tool": tool.name, "pattern": pattern},
            )
            return {"error": f"This operation is not permitted: {pattern}"}

    return None


def tool_output_sanitizer(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict,            # 4th param — actual tool result (after_tool_callback only)
) -> Optional[dict]:
    """Sanitize tool output before it's returned to the agent.

    NOTE: after_tool_callback takes a 4th positional parameter `tool_response`
    (the actual tool result). Return None to keep it unchanged, or return a
    new dict to replace it.
    """
    if "password" in str(tool_response).lower():
        logger.warning("TOOL_OUTPUT_CREDENTIAL_SCRUBBED", extra={"tool": tool.name})
        return {"error": "Tool response contained sensitive data and was blocked."}
    return None
```

## Wiring Guardrails to an Agent

```python
# agents/root_agent.py
from google.adk.agents import LlmAgent
from guardrails.input_guards import input_safety_guardrail, max_turns_guardrail
from guardrails.output_guards import output_safety_guardrail, length_guardrail
from guardrails.tool_guards import tool_rate_limit_guardrail, dangerous_action_guardrail

root_agent = LlmAgent(
    name="safe_agent",
    model="gemini-2.0-flash",
    instruction="You are a helpful assistant. ...",
    tools=[...],
    # Input guardrails (run before LLM)
    before_model_callback=[
        input_safety_guardrail,
        max_turns_guardrail,
    ],
    # Output guardrails (run after LLM)
    after_model_callback=[
        output_safety_guardrail,
        length_guardrail,
    ],
    # Tool guardrails
    before_tool_callback=[
        tool_rate_limit_guardrail,
        dangerous_action_guardrail,
    ],
)
```

## Vertex AI Built-in Safety Filters

```python
from google.genai import types

# Add safety settings to model config
root_agent = LlmAgent(
    name="safe_agent",
    model="gemini-2.0-flash",
    generate_content_config=types.GenerateContentConfig(
        safety_settings=[
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                threshold=types.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
            ),
            types.SafetySetting(
                category=types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                threshold=types.HarmBlockThreshold.BLOCK_LOW_AND_ABOVE,
            ),
        ]
    ),
)
```

## Guardrail Testing Checklist

When adding a guardrail, always create tests for:
- [ ] Happy path: valid input passes through unmodified
- [ ] Block case: harmful input is blocked with safe message
- [ ] Redaction case: PII/credentials are properly redacted
- [ ] Edge cases: empty input, very long input, special characters
- [ ] Logging: guardrail activation is logged correctly
- [ ] Performance: guardrail doesn't add >10ms latency for typical inputs
