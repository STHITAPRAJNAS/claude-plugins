# Skill: Google ADK Advanced Patterns

Expert-level patterns for production ADK deployments: Agent-to-Agent (A2A) protocol, FastAPI serving, session services, memory services, and authentication.

---

## 1. Agent-to-Agent (A2A) Protocol

A2A allows ADK agents to communicate with remote agents that expose an A2A-compliant HTTP endpoint, regardless of the framework they're built on.

### A2A Remote Agent (Server)

Expose your ADK agent as an A2A-compliant server that other agents can call:

```python
# a2a_server/server.py
import uuid
import asyncio
from typing import AsyncIterator
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
from pydantic import BaseModel
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from agents.root_agent import root_agent

app = FastAPI(title="A2A Agent Server")

# ── A2A Protocol Models ───────────────────────────────────────────────────────

class A2AMessage(BaseModel):
    role: str
    parts: list[dict]

class A2ARequest(BaseModel):
    message: A2AMessage
    session_id: str | None = None

class A2AAgentCard(BaseModel):
    """A2A Agent Card — describes this agent's capabilities."""
    name: str
    description: str
    url: str
    version: str = "1.0.0"
    capabilities: dict = {
        "streaming": True,
        "pushNotifications": False,
    }
    skills: list[dict] = []

# ── Session management ────────────────────────────────────────────────────────

session_service = InMemorySessionService()
runner = Runner(
    agent=root_agent,
    app_name="a2a_server",
    session_service=session_service,
)

# ── A2A Endpoints ─────────────────────────────────────────────────────────────

@app.get("/.well-known/agent.json", response_model=A2AAgentCard)
async def agent_card(request: Request):
    """A2A Agent Card — required for A2A discovery."""
    base_url = str(request.base_url).rstrip("/")
    return A2AAgentCard(
        name=root_agent.name,
        description=root_agent.description or "ADK agent",
        url=f"{base_url}/a2a",
        skills=[
            {
                "id": "default",
                "name": root_agent.name,
                "description": root_agent.description or "",
            }
        ],
    )

@app.post("/a2a")
async def handle_a2a_message(req: A2ARequest):
    """A2A message endpoint — receives messages from other agents."""
    session_id = req.session_id or str(uuid.uuid4())

    # Ensure session exists
    try:
        await session_service.get_session(
            app_name="a2a_server", user_id="a2a_client", session_id=session_id
        )
    except Exception:
        await session_service.create_session(
            app_name="a2a_server", user_id="a2a_client", session_id=session_id
        )

    # Build content from A2A message
    parts = []
    for p in req.message.parts:
        if "text" in p:
            parts.append(types.Part(text=p["text"]))
    content = types.Content(role="user", parts=parts)

    # Stream response
    async def event_generator() -> AsyncIterator[str]:
        async for event in runner.run_async(
            user_id="a2a_client",
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response() and event.content:
                for part in event.content.parts:
                    if hasattr(part, "text"):
                        # A2A streaming format
                        yield f'data: {{"role":"agent","parts":[{{"text":{part.text!r}}}]}}\n\n'
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@app.get("/health")
async def health():
    return {"status": "healthy", "agent": root_agent.name, "protocol": "a2a"}
```

### A2A Client — Calling Remote Agents

```python
# a2a_client/client.py
import httpx
import json
from typing import AsyncIterator
from pydantic import BaseModel
from google.adk.tools import FunctionTool

class A2AClientConfig(BaseModel):
    agent_url: str
    api_key: str | None = None
    timeout_seconds: float = 30.0

class RemoteAgentResponse(BaseModel):
    text: str
    session_id: str

class A2AClient:
    """Client for calling A2A-compliant remote agents."""

    def __init__(self, config: A2AClientConfig):
        self.config = config
        self._agent_card: dict | None = None

    async def get_agent_card(self) -> dict:
        """Fetch the remote agent's capabilities."""
        if self._agent_card:
            return self._agent_card
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.config.agent_url.rstrip('/')}/.well-known/agent.json",
                timeout=10.0,
            )
            resp.raise_for_status()
            self._agent_card = resp.json()
            return self._agent_card

    async def query(
        self,
        message: str,
        session_id: str | None = None,
    ) -> RemoteAgentResponse:
        """Send a message to the remote agent and collect the response."""
        import uuid
        session_id = session_id or str(uuid.uuid4())
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"

        payload = {
            "message": {"role": "user", "parts": [{"text": message}]},
            "session_id": session_id,
        }

        response_parts = []
        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            async with client.stream(
                "POST",
                f"{self.config.agent_url.rstrip('/')}/a2a",
                json=payload,
                headers=headers,
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if line.startswith("data: ") and line != "data: [DONE]":
                        try:
                            data = json.loads(line[6:])
                            for part in data.get("parts", []):
                                if "text" in part:
                                    response_parts.append(part["text"])
                        except json.JSONDecodeError:
                            pass

        return RemoteAgentResponse(
            text="".join(response_parts),
            session_id=session_id,
        )

    def as_adk_tool(self) -> FunctionTool:
        """Wrap this A2A client as an ADK tool for use in agent pipelines."""
        client = self

        async def call_remote_agent(message: str, session_id: str = None) -> str:
            """Call a remote A2A-compliant agent with a message.

            Args:
                message: The message to send to the remote agent
                session_id: Optional session ID for conversation continuity

            Returns:
                The remote agent's response as a string
            """
            result = await client.query(message, session_id)
            return result.text

        return FunctionTool(call_remote_agent)
```

### A2A Resilience: Circuit Breaker + Timeout

Remote agents can hang or become unavailable. Always wrap A2A calls with a timeout
and implement a circuit breaker to prevent cascading failures.

```python
# a2a_client/resilient_client.py
import asyncio
import logging
import time
from enum import Enum
from a2a_client.client import A2AClient, A2AClientConfig, RemoteAgentResponse

logger = logging.getLogger(__name__)

class CircuitState(Enum):
    CLOSED = "closed"       # Normal — requests pass through
    OPEN = "open"           # Failing — requests rejected immediately
    HALF_OPEN = "half_open" # Testing — one request allowed through

class ResilientA2AClient:
    """A2A client with circuit breaker and per-call timeout."""

    def __init__(
        self,
        config: A2AClientConfig,
        call_timeout_seconds: float = 15.0,
        failure_threshold: int = 5,    # open circuit after N failures
        recovery_timeout_seconds: float = 30.0,
    ):
        self._client = A2AClient(config)
        self._call_timeout = call_timeout_seconds
        self._failure_threshold = failure_threshold
        self._recovery_timeout = recovery_timeout_seconds
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float = 0

    def _record_success(self) -> None:
        self._failure_count = 0
        self._state = CircuitState.CLOSED

    def _record_failure(self) -> None:
        self._failure_count += 1
        self._last_failure_time = time.monotonic()
        if self._failure_count >= self._failure_threshold:
            logger.warning(
                "A2A_CIRCUIT_OPENED",
                extra={"agent_url": self._client.config.agent_url, "failures": self._failure_count},
            )
            self._state = CircuitState.OPEN

    def _should_attempt(self) -> bool:
        if self._state == CircuitState.CLOSED:
            return True
        if self._state == CircuitState.OPEN:
            if time.monotonic() - self._last_failure_time > self._recovery_timeout:
                self._state = CircuitState.HALF_OPEN
                return True
            return False
        return True  # HALF_OPEN — allow one through

    async def query(self, message: str, session_id: str | None = None) -> RemoteAgentResponse:
        if not self._should_attempt():
            logger.warning("A2A_CIRCUIT_BREAKER_REJECTED", extra={"state": self._state.value})
            return RemoteAgentResponse(
                text="Remote agent is temporarily unavailable. Please try again later.",
                session_id=session_id or "",
            )
        try:
            result = await asyncio.wait_for(
                self._client.query(message, session_id),
                timeout=self._call_timeout,
            )
            self._record_success()
            return result
        except asyncio.TimeoutError:
            self._record_failure()
            logger.error(
                "A2A_CALL_TIMEOUT",
                extra={"timeout_s": self._call_timeout, "agent": self._client.config.agent_url},
            )
            return RemoteAgentResponse(
                text="Remote agent did not respond in time. Please try again.",
                session_id=session_id or "",
            )
        except Exception as e:
            self._record_failure()
            logger.error("A2A_CALL_FAILED", extra={"error": str(e)})
            return RemoteAgentResponse(
                text="Remote agent encountered an error. Please try again later.",
                session_id=session_id or "",
            )
```

### Using A2A Client as an ADK Tool

```python
from a2a_client.client import A2AClient, A2AClientConfig
from google.adk.agents import LlmAgent

# Create client for a remote specialist agent
data_agent_client = A2AClient(
    A2AClientConfig(
        agent_url="https://data-agent.internal.company.com",
        api_key=os.environ["DATA_AGENT_API_KEY"],
    )
)

# Use as a tool in an orchestrator agent
orchestrator = LlmAgent(
    name="orchestrator",
    model="gemini-2.0-flash",
    instruction="""You are an orchestrator agent.
    For data analysis tasks, use the call_remote_agent tool to delegate to the data specialist agent.
    For other tasks, handle them directly.""",
    tools=[data_agent_client.as_adk_tool()],
)
```

---

## 2. FastAPI Wrapper with get_fast_api_app

ADK provides `get_fast_api_app()` to quickly create a production-ready FastAPI app:

```python
# serve.py
import os
from dotenv import load_dotenv
from google.adk.cli.fast_api import get_fast_api_app
from agents.root_agent import root_agent

load_dotenv()

# Create a FastAPI app from your ADK agent
app = get_fast_api_app(
    agents_dir="agents",          # Directory containing your agent module
    session_service_uri=os.environ.get(
        "SESSION_SERVICE_URI",
        "sqlite+aiosqlite:///./sessions.db"  # SQLite for local dev
        # PostgreSQL for production:
        # "postgresql+asyncpg://user:pass@host/db"
        # Omit for InMemory (dev only, no persistence)
    ),
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(","),
    web=True,           # Enable the ADK web UI at /dev-ui (disable in production)
    trace_to_cloud=False,  # Set True to send traces to Cloud Trace
)

# Add custom endpoints alongside ADK's built-in ones
from fastapi import HTTPException

@app.get("/custom/health")
async def custom_health():
    return {"status": "healthy", "agent": root_agent.name}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
        log_level="info",
    )
```

ADK's `get_fast_api_app()` auto-generates these endpoints:
- `POST /run` — Run agent (non-streaming)
- `POST /run_sse` — Run agent (Server-Sent Events streaming)
- `GET /apps/{app_name}/users/{user_id}/sessions` — List sessions
- `POST /apps/{app_name}/users/{user_id}/sessions` — Create session
- `GET /apps/{app_name}/users/{user_id}/sessions/{session_id}` — Get session
- `GET /dev-ui` — Web UI for local development

---

## 3. Session Services

### InMemorySessionService (Local Dev)

```python
from google.adk.sessions import InMemorySessionService

session_service = InMemorySessionService()
# All sessions are lost on restart — dev only
```

### DatabaseSessionService (Persistent, Single Instance)

```python
from google.adk.sessions import DatabaseSessionService

# SQLite (local/staging)
session_service = DatabaseSessionService(
    db_url="sqlite:///./sessions.db"
)

# PostgreSQL (production single region)
session_service = DatabaseSessionService(
    db_url=f"postgresql+asyncpg://{user}:{password}@{host}/{db}"
)
```

### VertexAiSessionService (Production, Managed)

```python
import os
from google.adk.sessions import VertexAiSessionService

session_service = VertexAiSessionService(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
)

# Usage
session = await session_service.create_session(
    app_name="my_app",
    user_id="user_001",
    session_id="session_abc",
    state={"user_preferences": {"language": "en"}},  # Optional initial state
)

# Get existing session
session = await session_service.get_session(
    app_name="my_app",
    user_id="user_001",
    session_id="session_abc",
)

# List user sessions
sessions = await session_service.list_sessions(
    app_name="my_app",
    user_id="user_001",
)

# Delete session
await session_service.delete_session(
    app_name="my_app",
    user_id="user_001",
    session_id="session_abc",
)
```

### Choosing a Session Service

| Service | Persistence | Scale | Cost | Use When |
|---|---|---|---|---|
| `InMemorySessionService` | None | Single process | Free | Local dev, unit tests |
| `DatabaseSessionService` | Yes | Single instance | Low | Staging, small prod |
| `VertexAiSessionService` | Yes | Auto-scale | Managed | Production on GCP |

---

## 4. Memory Services

Memory lets agents recall information across sessions (long-term memory vs. session state which is within-session).

### InMemoryMemoryService (Dev)

```python
from google.adk.memory import InMemoryMemoryService

memory_service = InMemoryMemoryService()
```

### VertexAiRagMemoryService (Production)

Uses Vertex AI RAG (Retrieval-Augmented Generation) for scalable long-term memory:

```python
import os
from google.adk.memory import VertexAiRagMemoryService

memory_service = VertexAiRagMemoryService(
    rag_corpus=os.environ["RAG_CORPUS_RESOURCE_NAME"],
    # Format: projects/{project}/locations/{location}/ragCorpora/{corpus_id}
    similarity_top_k=5,             # Retrieve top 5 relevant memories
    vector_distance_threshold=0.7,  # Similarity threshold (0-1)
)
```

### Setting Up RAG Corpus

```python
# scripts/setup_memory.py
import vertexai
from vertexai.preview import rag
import os

vertexai.init(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
)

# Create a RAG corpus for agent memory
corpus = rag.create_corpus(
    display_name="agent-memory",
    description="Long-term memory for ADK agent",
    embedding_model_config=rag.EmbeddingModelConfig(
        publisher_model="publishers/google/models/text-embedding-004"
    ),
)
print(f"RAG Corpus: {corpus.name}")
# Save this to GOOGLE_CLOUD_LOCATION env var
```

### Using Memory in Runner

```python
from google.adk.runners import Runner
from google.adk.sessions import VertexAiSessionService
from google.adk.memory import VertexAiRagMemoryService

runner = Runner(
    agent=root_agent,
    app_name="my_app",
    session_service=VertexAiSessionService(
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=os.environ["GOOGLE_CLOUD_LOCATION"],
    ),
    memory_service=VertexAiRagMemoryService(
        rag_corpus=os.environ["RAG_CORPUS_RESOURCE_NAME"],
    ),
)
# Agent can now use load_memory and memorize tools
```

### Memory Tools

```python
from google.adk.tools.memory_tool import load_memory, memorize

agent = LlmAgent(
    name="memory_agent",
    model="gemini-2.0-flash",
    instruction="""You have long-term memory. Use load_memory to recall past conversations.
    Use memorize to save important information for future sessions.""",
    tools=[load_memory, memorize],  # Built-in ADK memory tools
)
```

---

## 5. Authentication

### Service Account (Vertex AI Backend — Recommended)

```python
# Using Application Default Credentials (ADC)
# No code needed — set up via:
# gcloud auth application-default login          # Local dev
# Workload Identity Federation                   # CI/CD, GKE
# Service Account attached to Cloud Run/GCE      # Production

import os
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
os.environ["GOOGLE_CLOUD_PROJECT"] = "your-project"
os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"
# ADC is used automatically
```

### API Key Auth for HTTP Endpoints

```python
# serve/auth.py
import os
import secrets
from functools import lru_cache
from fastapi import HTTPException, Security, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

@lru_cache(maxsize=1)
def get_valid_api_keys() -> set[str]:
    """Load valid API keys from Secret Manager or env var."""
    # Production: load from Secret Manager
    # Local: load from env var (comma-separated)
    keys_str = os.environ.get("API_KEYS", "")
    return set(k.strip() for k in keys_str.split(",") if k.strip())

async def verify_bearer_token(
    credentials: HTTPAuthorizationCredentials = Security(security),
) -> str:
    """Verify Bearer token against configured API keys."""
    token = credentials.credentials
    valid_keys = get_valid_api_keys()
    if token not in valid_keys:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return token
```

### Google IAM Authentication (Cloud Run)

```python
# For Cloud Run — use IAM-based auth (no API keys needed)
# Callers must include an Identity Token in the Authorization header

# Calling a Cloud Run agent from another service:
import google.auth.transport.requests
import google.oauth2.id_token

async def get_identity_token(audience: str) -> str:
    """Get Google Identity Token for Cloud Run invocation."""
    auth_req = google.auth.transport.requests.Request()
    return google.oauth2.id_token.fetch_id_token(auth_req, audience)

async def call_cloud_run_agent(
    agent_url: str,
    message: str,
) -> str:
    """Call a Cloud Run ADK agent with IAM authentication."""
    token = await get_identity_token(agent_url)
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{agent_url}/query",
            json={"message": message},
            headers={"Authorization": f"Bearer {token}"},
        )
        resp.raise_for_status()
        return resp.json()["response"]
```

### OAuth2 for User-Facing Applications

```python
# serve/oauth.py
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

router = APIRouter()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

GOOGLE_CLIENT_ID = os.environ["GOOGLE_OAUTH_CLIENT_ID"]

async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict:
    """Verify Google ID token and return user info."""
    try:
        idinfo = id_token.verify_oauth2_token(
            token,
            google_requests.Request(),
            GOOGLE_CLIENT_ID,
        )
        return {
            "user_id": idinfo["sub"],
            "email": idinfo.get("email"),
            "name": idinfo.get("name"),
        }
    except ValueError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")

@router.post("/query")
async def query_agent(
    request: QueryRequest,
    current_user: dict = Depends(get_current_user),
):
    """Query agent with authenticated user context."""
    # Use user's Google ID as the ADK user_id for session isolation
    user_id = current_user["user_id"]
    ...
```

---

## Quick Decision Guide

| Need | Solution |
|---|---|
| Expose agent to other agents | A2A server (`server.py` above) |
| Call a remote agent from ADK | `A2AClient.as_adk_tool()` |
| Fast HTTP serving locally | `adk web` CLI |
| Production HTTP serving | `get_fast_api_app()` |
| Stateless/single-run | `InMemorySessionService` |
| Persistent sessions, single region | `DatabaseSessionService` |
| Persistent sessions, multi-region | `VertexAiSessionService` |
| Remember facts across sessions | `VertexAiRagMemoryService` |
| Machine-to-machine auth on GCP | ADC + IAM |
| API key auth (simple) | `HTTPBearer` + Secret Manager |
| User-facing auth | Google OAuth2 ID tokens |
