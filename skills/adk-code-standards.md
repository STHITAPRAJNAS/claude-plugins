# Skill: Python & Google ADK Code Standards

These are the mandatory code standards for all Python code written in this project. They combine Python engineering best practices with Google ADK-specific conventions. Apply them in every file you create or modify.

---

## 1. Python Language Standards

### Version & Runtime
- **Python 3.11+** is required. Use all 3.11+ features where they improve clarity.
- Use `match`/`case` for multi-branch dispatch on agent event types.
- Use `X | Y` union syntax instead of `Optional[X]` or `Union[X, Y]`.
- Use `list[str]` / `dict[str, int]` instead of `List[str]` / `Dict[str, int]` (PEP 585).

```python
# CORRECT
def process(result: str | None) -> list[dict]:

# WRONG
from typing import Optional, List, Dict
def process(result: Optional[str]) -> List[Dict]:
```

### Imports
- Standard library → third-party → local, each group separated by a blank line.
- Never use wildcard imports (`from module import *`).
- Import ADK classes by their full path — do not alias ADK internals.

```python
# CORRECT
import os
import logging
from typing import AsyncIterator

import httpx
from pydantic import BaseModel, Field

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.root_agent import root_agent
from tools.search import web_search_tool
```

### Type Annotations
- **All** function signatures must have full type annotations — parameters and return type.
- Use `TypeAlias` for complex repeated types.
- Annotate class attributes.

```python
from typing import TypeAlias

SessionId: TypeAlias = str
GuardrailCallback: TypeAlias = Callable[[CallbackContext, LlmRequest], LlmResponse | None]

class AgentConfig:
    name: str
    model: str
    max_turns: int = 20
```

### Constants
- Module-level constants in `UPPER_SNAKE_CASE`.
- Never hardcode values that may change — use constants or env vars.

```python
MAX_RESPONSE_CHARS = 8_000
DEFAULT_MODEL = "gemini-2.0-flash"
SAFETY_THRESHOLD = 0.8
```

### Error Handling
- Catch **specific** exceptions — never bare `except:` or `except Exception:` without re-raising or logging.
- Always log with `logger.exception()` (includes traceback) for unexpected errors.
- Return safe, user-friendly messages — never propagate raw exceptions to users.
- Use custom exception classes for domain errors.

```python
# CORRECT
class AgentError(Exception):
    """Base error for agent operations."""

class GuardrailViolation(AgentError):
    """Raised when input violates policy."""

try:
    result = await tool.execute(input)
except httpx.TimeoutException:
    logger.warning("Tool timeout", extra={"tool": tool.name, "timeout_s": timeout})
    return ToolOutput(error="The request timed out. Please try again.")
except httpx.HTTPStatusError as e:
    logger.error("Tool HTTP error", extra={"status": e.response.status_code})
    return ToolOutput(error="External service error. Please try again later.")

# WRONG
try:
    result = await tool.execute(input)
except:  # bare except
    return {"error": str(e)}  # leaks exception details
```

### Async
- All I/O operations must be `async` — no `requests`, no `time.sleep`.
- Use `httpx.AsyncClient` for HTTP. Create it once (as a class attribute or context variable), not per-call.
- Use `asyncio.gather` for parallel independent operations.

```python
# CORRECT — single shared client
class SearchTool:
    def __init__(self):
        self._client = httpx.AsyncClient(timeout=10.0)

    async def search(self, query: str) -> list[dict]:
        resp = await self._client.get(SEARCH_URL, params={"q": query})
        resp.raise_for_status()
        return resp.json()["results"]

# WRONG — creates a new client every call
async def search(query: str) -> list[dict]:
    async with httpx.AsyncClient() as client:  # overhead on every call
        ...
```

### Logging
- **Always** use structured logging with `extra={}` — never f-strings in log messages.
- Log at the right level: DEBUG (trace), INFO (normal operations), WARNING (recoverable issues), ERROR (failures needing attention).
- Use `logger = logging.getLogger(__name__)` at module level.
- Include `session_id` in every log that relates to a user request.

```python
import logging
logger = logging.getLogger(__name__)

# CORRECT
logger.info("Tool invoked", extra={"tool": "web_search", "session_id": session_id, "query_len": len(query)})
logger.warning("Rate limit hit", extra={"tool": "web_search", "count": count, "limit": limit})
logger.error("External API failed", extra={"status_code": resp.status_code, "url": url})

# WRONG
logger.info(f"Tool invoked: web_search, session: {session_id}")  # no structure
print(f"DEBUG: {result}")  # never use print in library code
```

### Environment & Configuration
- Read all configuration from environment variables.
- Provide defaults only for non-sensitive settings.
- Use `python-dotenv` for local development.
- Never read `.env` in production — use the environment directly.

```python
import os

MODEL = os.environ.get("AGENT_MODEL", "gemini-2.0-flash")
PROJECT = os.environ["GOOGLE_CLOUD_PROJECT"]           # required — no default
MAX_TURNS = int(os.environ.get("MAX_TURNS", "20"))
```

---

## 2. Google ADK-Specific Standards

### Agent Definitions

**Required fields** on every agent:
```python
agent = LlmAgent(
    name="snake_case_name",           # required, unique within the system
    model="gemini-2.0-flash",         # required, full model ID — never shorthand
    description="One sentence.",      # required — used by orchestrators for routing
    instruction="...",                # required
)
```

**`output_key` is mandatory on every sub-agent** in a pipeline:
```python
# CORRECT
sub = LlmAgent(name="analyzer", ..., output_key="analysis_result")

# WRONG — output is silently discarded
sub = LlmAgent(name="analyzer", ...)
```

**Agent naming** — `snake_case`, descriptive noun phrases:
```python
# CORRECT
name="research_agent"
name="data_extraction_pipeline"
name="policy_violation_guard"

# WRONG
name="Agent1"
name="myAgent"
name="ResearchAgent"
```

### Instructions

Instructions must specify: **role**, **scope** (what the agent handles and doesn't), **output format**, and **constraints**.

```python
instruction = """You are a {role description}.

## What you do
{specific capabilities}

## What you do NOT do
- {explicit exclusion 1}
- {explicit exclusion 2}

## Output format
{exact format — JSON schema, prose, structured sections}

## Constraints
- {hard constraint 1}
- {hard constraint 2}
"""
```

Use f-strings or `.format()` only for dynamic parts. Never embed session state keys manually — use ADK's `{key}` substitution:
```python
instruction = """Analyze the following data: {raw_data}
Previous analysis: {prior_analysis}
"""
# ADK substitutes {raw_data} and {prior_analysis} from session state automatically
```

### Tools

**Docstrings are the tool description** — ADK uses them verbatim for the model. Write them for an LLM reader, not a human developer:

```python
class SearchInput(BaseModel):
    query: str = Field(description="Specific search query. Be precise — vague queries return poor results.")
    max_results: int = Field(default=5, ge=1, le=20, description="Number of results to return (1-20).")

class SearchOutput(BaseModel):
    results: list[SearchResult] = Field(description="Ranked list of search results.")
    query_used: str = Field(description="The actual query submitted to the search API.")

async def web_search(input: SearchInput) -> SearchOutput:
    """Search the web for current information on a specific topic.

    Use this tool when you need factual information that may have changed recently,
    or when you need to verify claims with external sources.
    Do NOT use this for general knowledge questions you can answer directly.

    Args:
        input: Search parameters. Provide a specific, focused query.

    Returns:
        List of relevant web results with titles, URLs, and excerpts.
    """
```

**Tool rules:**
- One Pydantic model for input, one for output — never `dict` or raw primitives
- Every `Field` must have `description=`
- `Field` validators for constrained values: `ge=`, `le=`, `min_length=`, `pattern=`
- Async (`async def`) for all tools that do I/O
- Return a result object even on failure — include an `error: str | None` field

### Callbacks (Guardrails)

**Exact signatures** — ADK silently ignores callbacks with wrong signatures:

```python
from typing import Any
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext   # NOT callback_context

# before_model_callback — blocks or modifies input before the LLM call
def input_guard(
    callback_context: CallbackContext,   # MUST be first
    llm_request: LlmRequest,             # MUST be second
) -> LlmResponse | None:                 # None = proceed; LlmResponse = skip LLM
    ...

# after_model_callback — filters or modifies the LLM response
# Second param is LlmResponse (not LlmRequest!)
def output_guard(
    callback_context: CallbackContext,
    llm_response: LlmResponse,           # receives the model's response
) -> LlmResponse | None:                 # None = use as-is; LlmResponse = replace
    ...

# before_tool_callback — intercepts tool calls before execution
def before_tool_guard(
    tool: BaseTool,
    args: dict[str, Any],                # 'args', not 'tool_input'
    tool_context: ToolContext,
) -> dict | None:                        # None = allow; dict = skip tool, use as result
    ...

# after_tool_callback — sanitizes tool output after execution
# Takes a 4th positional parameter: the actual tool result
def after_tool_guard(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: ToolContext,
    tool_response: dict,                 # 4th param — only present on after_tool_callback
) -> dict | None:                        # None = use as-is; dict = replace result
    ...
```

**Every guardrail activation must be logged at WARNING level** with structured fields:
```python
logger.warning(
    "GUARDRAIL_ACTIVATED",
    extra={
        "guardrail": "input_pii_redaction",
        "session_id": callback_context.state.get("session_id"),
        "pii_types": found_types,
        "action": "redacted",
    },
)
```

### Session State

Access session state only through `callback_context.state` in callbacks or `tool_context.state` in tools. Never pass state as function arguments between agents.

```python
# CORRECT — reading state in callback
def my_guard(callback_context: CallbackContext, llm_request: LlmRequest):
    turn = callback_context.state.get("turn_count", 0)
    callback_context.state["turn_count"] = turn + 1

# CORRECT — agent instruction reads state via ADK substitution
instruction = "Previous step output: {step_one_result}"

# WRONG — manually threading state
def run_step_two(step_one_output: dict):  # don't pass state around manually
    ...
```

### Model IDs

Always use the full model ID string. Never use shorthand aliases:

```python
# CORRECT
model = "gemini-2.0-flash"
model = "gemini-2.0-pro"
model = "gemini-1.5-flash-002"

# WRONG — aliases may resolve to outdated versions
model = "gemini-pro"
model = "gemini-flash"
model = "latest"
```

---

## 3. Project Structure Standards

```
project/
├── agents/
│   ├── __init__.py          # exports root_agent
│   ├── root_agent.py        # single source of truth for the agent graph
│   └── sub_agents/          # only if sub-agents need their own modules
│       └── __init__.py
├── tools/
│   ├── __init__.py          # exports all tools
│   └── {domain}.py          # group tools by domain, one file per domain
├── guardrails/
│   ├── __init__.py
│   ├── input_guards.py
│   ├── output_guards.py
│   └── tool_guards.py       # only if tool-level guards needed
├── evals/
│   ├── datasets/            # JSON test cases only
│   ├── judges/              # LLM judge implementations
│   └── test_agent.py        # pytest runner
├── docs/
│   └── adr/                 # Architecture Decision Records
├── deployment/
│   ├── deploy_vertex.py
│   └── cloud_run/
│       ├── Dockerfile
│       └── main.py
├── .env.example
├── pyproject.toml
└── CLAUDE.md
```

Rules:
- One agent definition per file for non-trivial agents
- One tool domain per file (e.g., `tools/search.py`, `tools/database.py`)
- Never put business logic in `__init__.py` — only re-exports
- `agents/root_agent.py` is the single entry point — always import from here

---

## 4. Formatting & Linting

```toml
# pyproject.toml
[tool.ruff]
target-version = "py311"
line-length = 100
select = [
    "E",    # pycodestyle errors
    "W",    # pycodestyle warnings
    "F",    # pyflakes
    "I",    # isort
    "B",    # flake8-bugbear
    "C4",   # flake8-comprehensions
    "UP",   # pyupgrade
    "SIM",  # flake8-simplify
    "RUF",  # ruff-specific rules
]
ignore = ["E501"]  # line length handled by formatter

[tool.ruff.format]
quote-style = "double"
indent-style = "space"
line-ending = "lf"

[tool.mypy]
python_version = "3.11"
strict = true
ignore_missing_imports = true
```

Run before every commit:
```bash
ruff check . --fix
ruff format .
mypy agents/ tools/ guardrails/
```

---

## 5. Quick Reference — What Claude Must Always Do

| Rule | Correct | Wrong |
|---|---|---|
| Type hints | `def f(x: str) -> int:` | `def f(x):` |
| Union types | `str \| None` | `Optional[str]` |
| Pydantic for tool I/O | `class Input(BaseModel)` | `def tool(query: str) -> dict` |
| Field descriptions | `Field(description="...")` | `Field(...)` |
| Logging | `logger.info("msg", extra={...})` | `print(f"msg: {val}")` |
| Env vars | `os.environ["KEY"]` | `"hardcoded-value"` |
| Sub-agent output | `output_key="result"` set | missing `output_key` |
| Model ID | `"gemini-2.0-flash"` | `"gemini-pro"` |
| HTTP in tools | `async with httpx.AsyncClient` | `requests.get(...)` |
| Catching errors | `except httpx.TimeoutException:` | `except:` |
