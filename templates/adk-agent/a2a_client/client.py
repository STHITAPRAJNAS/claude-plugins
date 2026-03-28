"""A2A Client — call remote A2A-compliant agents from within ADK pipelines."""
import json
import uuid
import logging
from typing import AsyncIterator
import httpx
from pydantic import BaseModel, Field
from google.adk.tools import FunctionTool

logger = logging.getLogger(__name__)


class A2AClientConfig(BaseModel):
    agent_url: str = Field(description="Base URL of the remote A2A agent")
    api_key: str | None = Field(default=None, description="Bearer token for auth")
    timeout_seconds: float = Field(default=30.0, description="Request timeout")
    verify_ssl: bool = Field(default=True, description="Verify SSL certificates")


class RemoteAgentResponse(BaseModel):
    text: str
    session_id: str


class A2AClient:
    """Client for calling remote A2A-compliant agents."""

    def __init__(self, config: A2AClientConfig):
        self.config = config
        self._agent_card: dict | None = None

    @property
    def _headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        return headers

    async def get_agent_card(self) -> dict:
        """Fetch and cache the remote agent's A2A agent card."""
        if self._agent_card:
            return self._agent_card
        url = f"{self.config.agent_url.rstrip('/')}/.well-known/agent.json"
        async with httpx.AsyncClient(verify=self.config.verify_ssl) as client:
            resp = await client.get(url, timeout=10.0)
            resp.raise_for_status()
            self._agent_card = resp.json()
            logger.info(
                "A2A agent card fetched",
                extra={"name": self._agent_card.get("name"), "url": url},
            )
            return self._agent_card

    async def query(
        self,
        message: str,
        session_id: str | None = None,
    ) -> RemoteAgentResponse:
        """Send a message to the remote agent and return the full response."""
        session_id = session_id or str(uuid.uuid4())
        endpoint = f"{self.config.agent_url.rstrip('/')}/a2a"
        payload = {
            "message": {"role": "user", "parts": [{"text": message}]},
            "session_id": session_id,
        }

        response_parts = []
        async with httpx.AsyncClient(
            verify=self.config.verify_ssl,
            timeout=self.config.timeout_seconds,
        ) as client:
            async with client.stream(
                "POST", endpoint, json=payload, headers=self._headers
            ) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line.startswith("data: ") or line == "data: [DONE]":
                        continue
                    try:
                        data = json.loads(line[6:])
                        for part in data.get("parts", []):
                            if "text" in part:
                                response_parts.append(part["text"])
                    except json.JSONDecodeError:
                        pass

        return RemoteAgentResponse(text="".join(response_parts), session_id=session_id)

    def as_adk_tool(self, tool_name: str | None = None) -> FunctionTool:
        """
        Wrap this A2A client as an ADK FunctionTool.

        The tool can be passed directly to any LlmAgent's `tools` list.
        """
        client = self
        agent_name = tool_name or "remote_agent"

        async def call_remote_agent(message: str, session_id: str = "") -> str:
            """Call a remote AI agent and return its response.

            Use this tool to delegate tasks to specialized remote agents.
            Pass the full context needed for the remote agent to complete the task.

            Args:
                message: The complete message or task to send to the remote agent
                session_id: Optional session ID to maintain conversation continuity
                            across multiple calls to the same remote agent

            Returns:
                The remote agent's response as a string
            """
            result = await client.query(
                message=message,
                session_id=session_id or None,
            )
            logger.info(
                "Remote agent response received",
                extra={"agent": agent_name, "session_id": result.session_id},
            )
            return result.text

        # Rename the function to match the agent for better LLM tool selection
        call_remote_agent.__name__ = f"call_{agent_name}"
        call_remote_agent.__doc__ = call_remote_agent.__doc__

        return FunctionTool(call_remote_agent)
