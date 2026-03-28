# Skill: Google ADK Agent Deployment

You are an expert in deploying Google ADK agents to production on Google Cloud. Apply this skill whenever the user needs to deploy, configure, or operate their ADK agent in a production environment.

## Deployment Targets

| Target | Best For | Managed Scale | Cold Start |
|---|---|---|---|
| **Vertex AI Agent Engine** | Managed agent hosting, session state, built-in auth | Yes | ~2s |
| **Cloud Run** | Custom HTTP endpoint, max control, low cost | Yes | ~1-3s |
| **GKE** | Enterprise scale, custom networking, GPU support | Semi | <1s |
| **Cloud Functions** | Lightweight, event-driven agents | Yes | ~2s |

## Option 1: Vertex AI Agent Engine (Recommended)

```python
# deployment/deploy_vertex.py
import os
import vertexai
from vertexai import agent_engines
from agents.root_agent import root_agent

def deploy_to_vertex_ai(
    project: str,
    location: str,
    staging_bucket: str,
    display_name: str = "my-adk-agent",
    requirements: list[str] = None,
):
    """Deploy ADK agent to Vertex AI Agent Engine."""
    vertexai.init(project=project, location=location, staging_bucket=staging_bucket)

    requirements = requirements or [
        "google-cloud-aiplatform[adk,agent_engines]>=1.87.0",
        "python-dotenv>=1.0.0",
        "pydantic>=2.0.0",
    ]

    print(f"Deploying {display_name} to Vertex AI Agent Engine...")
    remote_agent = agent_engines.create(
        agent_engines.AdkApp(
            agent=root_agent,
            enable_tracing=True,
        ),
        requirements=requirements,
        display_name=display_name,
        description="Production ADK agent deployment",
    )

    print(f"✅ Deployed successfully!")
    print(f"   Resource name: {remote_agent.resource_name}")
    print(f"   API endpoint:  Use agent_engines.get('{remote_agent.resource_name}')")
    return remote_agent

if __name__ == "__main__":
    agent = deploy_to_vertex_ai(
        project=os.environ["GOOGLE_CLOUD_PROJECT"],
        location=os.environ["GOOGLE_CLOUD_LOCATION"],
        staging_bucket=f"gs://{os.environ['GOOGLE_CLOUD_PROJECT']}-agent-staging",
    )
```

### Query Deployed Agent

```python
import vertexai
from vertexai import agent_engines

vertexai.init(project=PROJECT_ID, location=LOCATION)

remote_agent = agent_engines.get(REMOTE_AGENT_RESOURCE_NAME)

# Create session
session = remote_agent.create_session(user_id="user_001")
print(f"Session ID: {session['id']}")

# Query the agent
response = remote_agent.stream_query(
    user_id="user_001",
    session_id=session["id"],
    message="What can you help me with?",
)

for chunk in response:
    if chunk.get("content"):
        print(chunk["content"]["parts"][0]["text"], end="", flush=True)
```

## Option 2: Cloud Run (Custom HTTP)

```python
# deployment/cloud_run/main.py
import os
import uuid
import asyncio
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google.adk.runners import Runner
from google.adk.sessions import VertexAiSessionService
from google.genai import types
from agents.root_agent import root_agent

app = FastAPI(title="ADK Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "").split(","),
    allow_methods=["POST"],
    allow_headers=["Authorization", "Content-Type"],
)

# Initialize runner
session_service = VertexAiSessionService(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
)
runner = Runner(
    agent=root_agent,
    app_name="adk-agent-api",
    session_service=session_service,
)

class QueryRequest(BaseModel):
    message: str
    session_id: str | None = None
    user_id: str = "anonymous"

class QueryResponse(BaseModel):
    response: str
    session_id: str

async def verify_api_key(x_api_key: str = Header(...)):
    """Simple API key auth — replace with IAM/OAuth2 for production."""
    if x_api_key != os.environ.get("API_KEY"):
        raise HTTPException(status_code=401, detail="Invalid API key")

@app.post("/query", response_model=QueryResponse)
async def query_agent(
    request: QueryRequest,
    _: None = Depends(verify_api_key),
):
    session_id = request.session_id or str(uuid.uuid4())

    try:
        # Ensure session exists
        try:
            await session_service.get_session(
                app_name="adk-agent-api",
                user_id=request.user_id,
                session_id=session_id,
            )
        except Exception:
            await session_service.create_session(
                app_name="adk-agent-api",
                user_id=request.user_id,
                session_id=session_id,
            )

        content = types.Content(
            role="user", parts=[types.Part(text=request.message)]
        )

        response_text = ""
        async for event in runner.run_async(
            user_id=request.user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response():
                response_text = event.content.parts[0].text

        return QueryResponse(response=response_text, session_id=session_id)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Agent error: {str(e)}")

@app.get("/health")
async def health():
    return {"status": "healthy", "agent": root_agent.name}
```

### Dockerfile

```dockerfile
# deployment/cloud_run/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir -e .

# Copy application
COPY agents/ agents/
COPY tools/ tools/
COPY guardrails/ guardrails/
COPY deployment/cloud_run/main.py .

# Run with uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
```

### Deploy to Cloud Run

```bash
# Build and deploy
gcloud run deploy adk-agent-service \
  --source . \
  --dockerfile deployment/cloud_run/Dockerfile \
  --region us-central1 \
  --allow-unauthenticated=false \
  --set-env-vars GOOGLE_CLOUD_PROJECT=$PROJECT_ID \
  --set-env-vars GOOGLE_CLOUD_LOCATION=us-central1 \
  --set-secrets API_KEY=adk-agent-api-key:latest \
  --service-account adk-agent-sa@$PROJECT_ID.iam.gserviceaccount.com \
  --memory 2Gi \
  --cpu 2 \
  --max-instances 10 \
  --min-instances 1
```

## IAM & Security Setup

```bash
# Create service account
gcloud iam service-accounts create adk-agent-sa \
  --display-name="ADK Agent Service Account"

# Grant necessary roles
SA="adk-agent-sa@$PROJECT_ID.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA" \
  --role="roles/aiplatform.user"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SA" \
  --role="roles/secretmanager.secretAccessor"

# Store API key in Secret Manager
echo -n "$(openssl rand -hex 32)" | \
  gcloud secrets create adk-agent-api-key --data-file=-
```

## Monitoring & Observability

```python
# deployment/observability.py
import logging
import json
from google.cloud import logging as cloud_logging
from opentelemetry import trace
from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

def setup_observability(project_id: str):
    """Configure Cloud Logging and Cloud Trace for production."""
    # Structured logging to Cloud Logging
    cloud_logging.Client(project=project_id).setup_logging(
        log_level=logging.INFO,
    )

    # Distributed tracing with Cloud Trace
    provider = TracerProvider()
    provider.add_span_processor(
        BatchSpanProcessor(CloudTraceSpanExporter(project_id=project_id))
    )
    trace.set_tracer_provider(provider)

    logging.info("Observability configured", extra={"project": project_id})
```

## Pre-Deployment Checklist

- [ ] Evals pass at ≥80% (run `pytest evals/ -v`)
- [ ] All guardrails tested and active
- [ ] No hardcoded credentials (run `git secrets --scan`)
- [ ] Service account has minimal required permissions
- [ ] Health check endpoint responds
- [ ] Structured logging configured
- [ ] Error handling returns safe messages (no stack traces to users)
- [ ] Rate limiting configured at infrastructure level (Cloud Armor or API Gateway)
- [ ] `.env` not committed — use Secret Manager in production
