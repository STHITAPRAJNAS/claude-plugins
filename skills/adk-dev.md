# Skill: Google ADK Agent Development

You are an expert in building production-grade AI agent applications using the **Google Agent Development Kit (ADK)**. Follow this skill whenever the user asks you to build, scaffold, modify, or explain ADK agent code.

## Core ADK Concepts

### Agent Types — Choosing the Right One

| Agent Type | Use When |
|---|---|
| `LlmAgent` | Natural language reasoning, tool use, open-ended tasks |
| `SequentialAgent` | Ordered pipeline where each step depends on the previous |
| `ParallelAgent` | Independent subtasks that can run concurrently |
| `LoopAgent` | Iterative refinement until a condition is met |
| `BaseAgent` | Custom orchestration logic (subclass for full control) |

### Minimal Working Agent

```python
from google.adk.agents import LlmAgent
from google.adk.tools import google_search
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

root_agent = LlmAgent(
    name="research_agent",
    model="gemini-2.0-flash",
    description="A research agent that answers questions using web search.",
    instruction="""You are a precise research assistant.
    Use the search tool to find current, accurate information.
    Always cite your sources in your response.
    Keep responses concise and factual.""",
    tools=[google_search],
    output_key="research_result",  # Saves output to session state
)
```

### Multi-Agent Architecture Pattern

```python
from google.adk.agents import LlmAgent, SequentialAgent, ParallelAgent

# Specialist sub-agents
analyzer = LlmAgent(
    name="analyzer",
    model="gemini-2.0-flash",
    instruction="Analyze the input and extract key entities and intents. Output structured JSON.",
    output_key="analysis",
)

researcher = LlmAgent(
    name="researcher",
    model="gemini-2.0-flash",
    instruction="Using the analysis in session state, research each entity. Output findings as JSON.",
    tools=[google_search],
    output_key="research",
)

synthesizer = LlmAgent(
    name="synthesizer",
    model="gemini-2.0-flash",
    instruction="Synthesize the research findings into a clear, actionable report.",
    output_key="final_report",
)

# Orchestrator
root_agent = SequentialAgent(
    name="research_pipeline",
    description="Multi-step research pipeline",
    sub_agents=[analyzer, researcher, synthesizer],
)
```

### Tool Definition Best Practices

```python
from google.adk.tools import FunctionTool
from pydantic import BaseModel, Field
from typing import Optional

class SearchInput(BaseModel):
    query: str = Field(description="The search query to execute")
    max_results: int = Field(default=5, description="Maximum number of results to return")

class SearchResult(BaseModel):
    results: list[dict] = Field(description="List of search results with title, url, snippet")
    total_found: int = Field(description="Total number of results found")

def web_search(input: SearchInput) -> SearchResult:
    """Search the web for information on a given query.

    Args:
        input: Search parameters including query string and result limit

    Returns:
        Structured search results with titles, URLs, and snippets
    """
    # Implementation here
    ...

search_tool = FunctionTool(web_search)
```

### Session State Management

```python
# Reading from session state in agent instruction
instruction = """
You have access to the following context from previous steps:
- Analysis results: {analysis}
- Research findings: {research}

Use this context to generate your final response.
"""

# Writing to session state via output_key
agent = LlmAgent(
    name="step_one",
    instruction="...",
    output_key="step_one_result",  # Writes output to session state["step_one_result"]
)

# Manual session state manipulation (in tools or callbacks)
from google.adk.agents.callback_context import CallbackContext

def my_tool(input: MyInput, tool_context) -> MyOutput:
    # Read state
    previous = tool_context.state.get("previous_result")
    # Write state
    tool_context.state["my_tool_output"] = {"data": "value"}
```

### Runner and Session Setup

```python
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService, VertexAiSessionService
import os

# Local development
session_service = InMemorySessionService()

# Production (Vertex AI)
session_service = VertexAiSessionService(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
)

runner = Runner(
    agent=root_agent,
    app_name="my_agent_app",
    session_service=session_service,
)

# Run the agent
async def run_agent(user_message: str, session_id: str = None):
    import uuid
    session_id = session_id or str(uuid.uuid4())
    session = await session_service.create_session(
        app_name="my_agent_app",
        user_id="user_001",
        session_id=session_id,
    )
    content = types.Content(role="user", parts=[types.Part(text=user_message)])
    async for event in runner.run_async(
        user_id="user_001",
        session_id=session_id,
        new_message=content,
    ):
        if event.is_final_response():
            return event.content.parts[0].text
```

## Development Workflow

1. **Define agent purpose** — Write the instruction as a clear role + constraints + output format
2. **Identify tools** — List all external capabilities the agent needs
3. **Choose architecture** — Single agent for simple tasks, multi-agent for complex pipelines
4. **Implement tools first** — Tools are the hardest part; get them right before wiring agents
5. **Write evals before coding** — Define what "good" looks like upfront
6. **Add guardrails** — Define what the agent must never do
7. **Test locally** with `adk web` UI before deploying

## Environment Setup

```bash
# Install ADK
pip install google-cloud-aiplatform[adk,agent_engines] python-dotenv

# .env file
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=us-central1
GOOGLE_GENAI_USE_VERTEXAI=TRUE  # Use Vertex AI backend

# Authenticate
gcloud auth application-default login
```

## pyproject.toml Template

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.backends.legacy:build"

[project]
name = "my-adk-agent"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "google-cloud-aiplatform[adk,agent_engines]>=1.87.0",
    "python-dotenv>=1.0.0",
    "pydantic>=2.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "pytest-cov>=5.0.0",
]
```
