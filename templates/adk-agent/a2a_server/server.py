"""A2A-compliant FastAPI server for this ADK agent.

Exposes your agent so other agents (ADK or otherwise) can call it
using the A2A protocol.

Start: uvicorn a2a_server.server:app --host 0.0.0.0 --port 8080
"""
import uuid
import os
from typing import AsyncIterator
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from agents.root_agent import root_agent
import json

app = FastAPI(title=f"{root_agent.name} — A2A Server")

# ── Auth ──────────────────────────────────────────────────────────────────────

security = HTTPBearer(auto_error=False)

async def optional_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> str | None:
    """Optional Bearer token auth. Set API_KEY env var to enable."""
    required_key = os.environ.get("API_KEY")
    if not required_key:
        return None  # Auth not configured — open access (secure at infra level)
    if not credentials or credentials.credentials != required_key:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return credentials.credentials

# ── Session & Runner ──────────────────────────────────────────────────────────

_session_service = InMemorySessionService()
_runner = Runner(
    agent=root_agent,
    app_name="a2a_server",
    session_service=_session_service,
)

# ── A2A Models ────────────────────────────────────────────────────────────────

class A2AMessagePart(BaseModel):
    text: str | None = None

class A2AMessage(BaseModel):
    role: str
    parts: list[dict]

class A2ARequest(BaseModel):
    message: A2AMessage
    session_id: str | None = None

# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.get("/.well-known/agent.json")
async def agent_card(request: Request):
    """A2A Agent Card — required for A2A protocol discovery."""
    base_url = str(request.base_url).rstrip("/")
    return {
        "name": root_agent.name,
        "description": root_agent.description or "ADK agent",
        "url": f"{base_url}/a2a",
        "version": "1.0.0",
        "capabilities": {
            "streaming": True,
            "pushNotifications": False,
        },
        "skills": [
            {
                "id": "default",
                "name": root_agent.name,
                "description": root_agent.description or "",
            }
        ],
    }

@app.post("/a2a")
async def handle_a2a(
    req: A2ARequest,
    _: str | None = Depends(optional_auth),
):
    """A2A message endpoint — receives and streams agent responses."""
    session_id = req.session_id or str(uuid.uuid4())

    # Ensure session
    try:
        await _session_service.get_session(
            app_name="a2a_server", user_id="a2a", session_id=session_id
        )
    except Exception:
        await _session_service.create_session(
            app_name="a2a_server", user_id="a2a", session_id=session_id
        )

    # Build ADK content
    parts = [
        types.Part(text=p["text"])
        for p in req.message.parts
        if p.get("text")
    ]
    content = types.Content(role="user", parts=parts)

    async def stream() -> AsyncIterator[str]:
        async for event in _runner.run_async(
            user_id="a2a", session_id=session_id, new_message=content
        ):
            if event.is_final_response() and event.content:
                for part in event.content.parts:
                    if hasattr(part, "text") and part.text:
                        payload = json.dumps({
                            "role": "agent",
                            "parts": [{"text": part.text}],
                            "session_id": session_id,
                        })
                        yield f"data: {payload}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")

@app.get("/health")
async def health():
    return {"status": "healthy", "agent": root_agent.name}
