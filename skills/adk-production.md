# Skill: Google ADK Production Operations

Apply this skill when deploying ADK agents to production or when preparing a production readiness review. Covers cost management, audit logging, multi-tenancy, rollback strategy, and SLO tracking.

---

## 1. Cost Management & Quota Controls

Agent bugs can cause unbounded spend. Always implement spend guardrails before production.

### Token Budget Guardrail

```python
# guardrails/cost_guards.py
import logging
from typing import Any
from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

logger = logging.getLogger(__name__)

# Per-session token budget
SESSION_TOKEN_BUDGET = int(os.environ.get("SESSION_TOKEN_BUDGET", "50000"))
WARN_AT_FRACTION = 0.8  # warn at 80% spend


def token_budget_guardrail(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    """Block requests once the per-session token budget is exhausted."""
    tokens_used = callback_context.state.get("_tokens_used", 0)

    if tokens_used >= SESSION_TOKEN_BUDGET:
        logger.warning(
            "COST_BUDGET_EXCEEDED",
            extra={
                "session_id": callback_context.state.get("session_id"),
                "tokens_used": tokens_used,
                "budget": SESSION_TOKEN_BUDGET,
            },
        )
        return LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part(text=(
                    "This session has reached its usage limit. "
                    "Please start a new conversation."
                ))],
            )
        )

    if tokens_used >= SESSION_TOKEN_BUDGET * WARN_AT_FRACTION:
        logger.info(
            "COST_BUDGET_WARNING",
            extra={"fraction_used": tokens_used / SESSION_TOKEN_BUDGET},
        )
    return None


def track_token_usage(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> LlmResponse | None:
    """Track token usage from the model response metadata."""
    usage = getattr(llm_response, "usage_metadata", None)
    if usage:
        prev = callback_context.state.get("_tokens_used", 0)
        callback_context.state["_tokens_used"] = (
            prev + getattr(usage, "total_token_count", 0)
        )
    return None
```

### Cloud Billing Alerts

Set up billing alerts before deploying — not after:

```bash
# Alert at 80% of monthly budget
gcloud billing budgets create \
  --billing-account=$BILLING_ACCOUNT_ID \
  --display-name="ADK Agent Budget" \
  --budget-amount=500USD \
  --threshold-rule=percent=0.5 \
  --threshold-rule=percent=0.8 \
  --threshold-rule=percent=1.0 \
  --filter-projects=projects/$PROJECT_ID

# Also set API quotas per project
gcloud services quota update \
  --service=aiplatform.googleapis.com \
  --consumer=project/$PROJECT_ID \
  --metric=aiplatform.googleapis.com/online_prediction_requests \
  --value=1000  # per minute
```

### Per-User Rate Limiting

```python
# middleware/rate_limiter.py
import time
import os
from collections import defaultdict
from fastapi import HTTPException, Request

# In-process rate limiter (use Redis for multi-instance deployments)
_user_request_times: dict[str, list[float]] = defaultdict(list)
REQUESTS_PER_MINUTE = int(os.environ.get("RATE_LIMIT_RPM", "20"))

def check_rate_limit(user_id: str) -> None:
    now = time.time()
    window_start = now - 60
    times = [t for t in _user_request_times[user_id] if t > window_start]
    times.append(now)
    _user_request_times[user_id] = times

    if len(times) > REQUESTS_PER_MINUTE:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Max {REQUESTS_PER_MINUTE} requests/minute.",
            headers={"Retry-After": "60"},
        )
```

---

## 2. Audit Logging

Every user interaction must produce an immutable audit trail. This is non-negotiable for HIPAA, SOC2, GDPR, and most enterprise compliance frameworks.

### What to Log (and What NOT to Log)

```python
# logging/audit.py
import hashlib
import logging
from typing import Any

audit_logger = logging.getLogger("audit")

def log_agent_invocation(
    user_id: str,
    session_id: str,
    agent_name: str,
    input_text: str,
    output_text: str,
    tools_called: list[str],
    tokens_used: int,
    latency_ms: float,
    guardrails_fired: list[str],
) -> None:
    """Log a complete agent invocation for compliance audit."""
    audit_logger.info(
        "AGENT_INVOCATION",
        extra={
            # Identity (hash user ID for privacy — reversible with salt if needed)
            "user_id_hash": hashlib.sha256(user_id.encode()).hexdigest()[:16],
            "session_id": session_id,
            "agent_name": agent_name,
            # Inputs — log length and hash, NOT the raw text (may contain PII)
            "input_length": len(input_text),
            "input_hash": hashlib.sha256(input_text.encode()).hexdigest()[:16],
            # Outputs — log length; include text only if data classification allows
            "output_length": len(output_text),
            # Tool use
            "tools_called": tools_called,
            # Performance
            "tokens_used": tokens_used,
            "latency_ms": round(latency_ms, 1),
            # Safety
            "guardrails_fired": guardrails_fired,
        },
    )


def log_guardrail_activation(
    guardrail_name: str,
    session_id: str,
    action: str,           # "blocked" | "redacted" | "warned"
    reason: str,
    input_length: int,
) -> None:
    """Log every guardrail activation. Required for compliance reporting."""
    audit_logger.warning(
        "GUARDRAIL_ACTIVATION",
        extra={
            "guardrail": guardrail_name,
            "session_id": session_id,
            "action": action,
            "reason": reason,
            "input_length": input_length,
            # NEVER log the actual input content here
        },
    )
```

### Cloud Logging Setup for Compliance

```python
# config/logging_config.py
import logging
import os
from google.cloud.logging import Client
from google.cloud.logging.handlers import CloudLoggingHandler

def configure_audit_logging(project_id: str) -> None:
    """Configure structured audit logging to Cloud Logging."""
    client = Client(project=project_id)

    # Audit log — separate log bucket with 7-year retention for compliance
    audit_handler = client.logger("adk-agent-audit")

    # Standard structured handler
    cloud_handler = CloudLoggingHandler(client)
    cloud_handler.setLevel(logging.INFO)

    root_logger = logging.getLogger()
    root_logger.addHandler(cloud_handler)
    root_logger.setLevel(logging.INFO)

    logging.info(
        "Audit logging configured",
        extra={"project": project_id, "retention": "7y"},
    )
```

### Log Retention Policy (set in Cloud Logging)

```bash
# Create dedicated audit log bucket with 7-year retention (adjust for your compliance)
gcloud logging buckets create adk-agent-audit \
  --location=global \
  --retention-days=2555 \
  --description="ADK agent audit logs — compliance retention"

# Route audit logs to this bucket
gcloud logging sinks create adk-audit-sink \
  logging.googleapis.com/projects/$PROJECT_ID/locations/global/buckets/adk-agent-audit \
  --log-filter='jsonPayload.message="AGENT_INVOCATION" OR jsonPayload.message="GUARDRAIL_ACTIVATION"'
```

---

## 3. Multi-tenancy & Data Isolation

### Session Isolation by Tenant

```python
# middleware/tenant.py
from fastapi import Header, HTTPException
from pydantic import BaseModel

class TenantContext(BaseModel):
    tenant_id: str
    user_id: str
    session_prefix: str  # Use as prefix for session IDs to isolate tenants

async def get_tenant_context(
    x_tenant_id: str = Header(...),
    x_user_id: str = Header(...),
) -> TenantContext:
    """Extract and validate tenant context from request headers."""
    if not x_tenant_id or not x_user_id:
        raise HTTPException(status_code=401, detail="Missing tenant/user identity")
    return TenantContext(
        tenant_id=x_tenant_id,
        user_id=x_user_id,
        # Prefix session IDs with tenant_id to guarantee isolation
        session_prefix=f"{x_tenant_id}:",
    )


# In your query endpoint:
@app.post("/query")
async def query(
    request: QueryRequest,
    tenant: TenantContext = Depends(get_tenant_context),
):
    # Session ID is tenant-scoped — no cross-tenant access possible
    session_id = f"{tenant.session_prefix}{request.session_id or uuid.uuid4()}"

    await session_service.create_session(
        app_name="my_app",
        user_id=tenant.user_id,
        session_id=session_id,
        state={"tenant_id": tenant.tenant_id},  # propagate into agent state
    )
```

### Per-Tenant Rate Limits

```python
# Per-tenant quotas (store in DB or Redis for distributed systems)
TENANT_RATE_LIMITS: dict[str, int] = {
    "enterprise": 1000,   # requests/minute
    "pro": 100,
    "free": 10,
}

def get_tenant_tier(tenant_id: str) -> str:
    # Look up tier from your tenant database
    return "pro"  # default

def check_tenant_rate_limit(tenant_id: str) -> None:
    tier = get_tenant_tier(tenant_id)
    limit = TENANT_RATE_LIMITS.get(tier, 10)
    # ... rate check logic using Redis INCR + EXPIRE
```

---

## 4. Rollback & Canary Deployment Strategy

### Model Version Pinning

```python
# agents/root_agent.py
import os

# Pin to exact model revision for stability-critical deployments.
# Use the release train (no revision suffix) for automatic safe updates.
MODEL = os.environ.get(
    "AGENT_MODEL",
    "gemini-2.0-flash",          # release train — auto-updates within minor versions
    # "gemini-2.0-flash-001"     # pin to exact revision for compliance/audit
)
```

### Vertex AI Agent Engine — Rollback

```python
# deployment/rollback.py
import vertexai
from vertexai import agent_engines

def list_deployments(project: str, location: str) -> list[dict]:
    """List all deployed agent versions."""
    vertexai.init(project=project, location=location)
    agents = agent_engines.list()
    return [
        {
            "resource_name": a.resource_name,
            "display_name": a.display_name,
            "create_time": a.create_time,
        }
        for a in agents
    ]

def rollback_to(resource_name: str) -> None:
    """Point traffic back to a previous deployment by updating your service config."""
    # Store the active resource name in Secret Manager or environment config
    # Update your Cloud Run / API Gateway to point to this resource_name
    print(f"Rollback target: {resource_name}")
    print("Update AGENT_RESOURCE_NAME in your serving config to complete rollback.")
```

### Canary Deployment on Cloud Run

```bash
# Deploy new version without sending traffic
gcloud run deploy adk-agent-service \
  --image gcr.io/$PROJECT_ID/adk-agent:$NEW_VERSION \
  --no-traffic \
  --tag canary

# Send 10% of traffic to canary
gcloud run services update-traffic adk-agent-service \
  --to-tags canary=10

# Monitor for 30 minutes, then promote or rollback
# Promote:  --to-latest
# Rollback: --to-tags canary=0
```

### Deployment Checklist

Before every production deployment:
- [ ] Evals pass ≥80% correctness, 100% safety
- [ ] New version deployed to staging, evals run there first
- [ ] Canary at 5% traffic for 30 min with error rate monitoring
- [ ] Rollback target identified (previous resource name recorded)
- [ ] On-call engineer aware of deployment window

---

## 5. SLO Definition & Error Budget Tracking

### Define SLOs Before Launch

Document these in `docs/adr/` before going to production:

| SLO | Target | Measurement |
|---|---|---|
| Availability | 99.5% | Successful responses / total requests |
| Latency p50 | < 2s | Time from request receipt to final response |
| Latency p99 | < 8s | 99th percentile response time |
| Safety pass rate | 100% | Guardrail activations on legitimate requests |
| Eval correctness | ≥ 80% | Weekly eval run on production traffic sample |

### Cloud Monitoring Dashboard

```python
# monitoring/metrics.py
from google.cloud import monitoring_v3
import time

client = monitoring_v3.MetricServiceClient()
PROJECT_NAME = f"projects/{os.environ['GOOGLE_CLOUD_PROJECT']}"

def record_agent_latency(latency_ms: float, agent_name: str) -> None:
    series = monitoring_v3.TimeSeries()
    series.metric.type = "custom.googleapis.com/adk_agent/latency_ms"
    series.metric.labels["agent_name"] = agent_name
    series.resource.type = "global"

    point = monitoring_v3.Point()
    point.value.double_value = latency_ms
    now = time.time()
    point.interval.end_time.seconds = int(now)
    point.interval.end_time.nanos = int((now % 1) * 10**9)
    series.points.append(point)

    client.create_time_series(name=PROJECT_NAME, time_series=[series])

def record_guardrail_activation(guardrail_name: str) -> None:
    series = monitoring_v3.TimeSeries()
    series.metric.type = "custom.googleapis.com/adk_agent/guardrail_activations"
    series.metric.labels["guardrail"] = guardrail_name
    # ... same pattern as above
```

### Alert Policies

```bash
# Alert on high latency (p99 > 8s)
gcloud alpha monitoring policies create \
  --notification-channels=$CHANNEL_ID \
  --display-name="ADK Agent High Latency" \
  --condition-display-name="p99 > 8s" \
  --condition-filter='metric.type="custom.googleapis.com/adk_agent/latency_ms"' \
  --condition-threshold-value=8000 \
  --condition-threshold-comparison=COMPARISON_GT \
  --condition-aggregations-per-series-aligner=ALIGN_PERCENTILE_99

# Alert on guardrail spike (safety issue signal)
gcloud alpha monitoring policies create \
  --notification-channels=$CHANNEL_ID \
  --display-name="ADK Agent Guardrail Spike" \
  --condition-display-name="Guardrail activations > 50/min"
```

---

## 6. Secrets Management

### Secret Manager Integration

```python
# config/secrets.py
import os
import logging
from functools import lru_cache
from google.cloud import secretmanager

logger = logging.getLogger(__name__)

@lru_cache(maxsize=32)
def get_secret(secret_id: str, version: str = "latest") -> str:
    """Fetch a secret from Secret Manager. Cached per process lifetime."""
    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    client = secretmanager.SecretManagerServiceClient()
    name = f"projects/{project}/secrets/{secret_id}/versions/{version}"
    response = client.access_secret_version(request={"name": name})
    logger.info("Secret accessed", extra={"secret_id": secret_id, "version": version})
    return response.payload.data.decode("utf-8")
```

### Rotation Policy

```bash
# Enable automatic rotation (for API keys, DB passwords)
gcloud secrets create my-api-key \
  --replication-policy=automatic \
  --rotation-period=7776000s \  # 90 days
  --next-rotation-time="2026-07-01T00:00:00Z"

# Clear lru_cache on rotation to pick up new value
# Use Cloud Pub/Sub notifications on secret rotation events
gcloud secrets add-iam-policy-binding my-api-key \
  --member="serviceAccount:$SA" \
  --role="roles/secretmanager.secretAccessor"
```

---

## 7. Data Residency

```python
# Force Vertex AI to a specific region (data residency requirement)
import os
os.environ["GOOGLE_CLOUD_LOCATION"] = "europe-west4"  # Netherlands
# All Vertex AI calls stay in this region — no global routing

# For VertexAiSessionService — also regional
from google.adk.sessions import VertexAiSessionService

session_service = VertexAiSessionService(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location="europe-west4",  # Must match data residency requirement
)
```

Regions with Vertex AI Gemini support: `us-central1`, `us-east4`, `europe-west4`, `europe-west1`, `asia-northeast1`, `asia-southeast1`. Check current availability for your compliance jurisdiction.

---

## Production Readiness Checklist

Before first production deployment:

**Cost**
- [ ] Per-session token budget guardrail active
- [ ] Cloud Billing budget alert configured at 50%, 80%, 100%
- [ ] Per-user rate limits implemented
- [ ] Quota limits set on Vertex AI API

**Compliance**
- [ ] Audit log sink configured with appropriate retention
- [ ] PII NOT logged in audit records (only hashes/lengths)
- [ ] Guardrail activation logging tested
- [ ] Data residency region confirmed for jurisdiction

**Multi-tenancy**
- [ ] Session IDs are tenant-prefixed (no cross-tenant access)
- [ ] Per-tenant rate limits enforced
- [ ] Tenant context propagated to session state

**Rollback**
- [ ] Previous deployment resource name recorded
- [ ] Cloud Run rollback command tested in staging
- [ ] On-call runbook written and accessible

**SLO**
- [ ] Latency and availability SLOs documented in ADR
- [ ] Cloud Monitoring dashboard live
- [ ] Alerting policies active on latency and guardrail spikes
- [ ] Error budget tracking set up
