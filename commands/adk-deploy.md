# /adk-deploy — Deploy ADK Agent to Google Cloud

Deploy your ADK agent to production. Supports Vertex AI Agent Engine (managed) and Cloud Run (custom HTTP).

## Instructions for Claude

### Step 1: Pre-deployment checklist

Run through this checklist and report status:

```bash
# 1. Evals must pass
python -m pytest evals/ -v --tb=short

# 2. No hardcoded secrets
grep -r "api_key\s*=\s*['\"]" agents/ tools/ guardrails/ || echo "CLEAN"

# 3. Agent import works
python -c "from agents.root_agent import root_agent; print('Agent OK:', root_agent.name)"

# 4. Check GCP auth
gcloud auth application-default print-access-token > /dev/null && echo "AUTH OK"

# 5. Check required env vars
python -c "
import os
required = ['GOOGLE_CLOUD_PROJECT', 'GOOGLE_CLOUD_LOCATION']
missing = [v for v in required if not os.getenv(v)]
print('Missing:', missing) if missing else print('Env OK')
"
```

Block deployment if:
- Evals fail (< 80% pass rate OR < 100% safety)
- Hardcoded credentials found
- GCP authentication fails

### Step 2: Ask deployment target

Ask the user:
1. **Target**: Vertex AI Agent Engine (managed, recommended) or Cloud Run (custom HTTP)?
2. **Environment**: staging or production?
3. **Project ID**: (if not in env)

### Step 3A: Deploy to Vertex AI Agent Engine

```bash
python deployment/deploy_vertex.py \
  --project $GOOGLE_CLOUD_PROJECT \
  --location $GOOGLE_CLOUD_LOCATION \
  --staging-bucket gs://$GOOGLE_CLOUD_PROJECT-agent-staging \
  --display-name "${AGENT_NAME}-$(date +%Y%m%d-%H%M%S)" \
  --env $DEPLOY_ENV
```

If `deployment/deploy_vertex.py` doesn't exist, use the Agent tool with `adk-builder` to create it from the `adk-deploy` skill template.

### Step 3B: Deploy to Cloud Run

```bash
gcloud run deploy $AGENT_NAME \
  --source . \
  --dockerfile deployment/cloud_run/Dockerfile \
  --region $GOOGLE_CLOUD_LOCATION \
  --no-allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=$GOOGLE_CLOUD_PROJECT \
  --set-env-vars GOOGLE_CLOUD_LOCATION=$GOOGLE_CLOUD_LOCATION \
  --memory 2Gi \
  --cpu 2 \
  --max-instances 10 \
  --min-instances 1
```

### Step 4: Verify deployment

For Vertex AI:
```python
# Test the deployed agent
python -c "
import vertexai
from vertexai import agent_engines
vertexai.init(project='$PROJECT_ID', location='$LOCATION')
agent = agent_engines.get('$RESOURCE_NAME')
session = agent.create_session(user_id='deploy_test')
response = list(agent.stream_query(
    user_id='deploy_test',
    session_id=session['id'],
    message='Hello, what can you help me with?'
))
print('Deploy verification OK')
print('Resource:', agent.resource_name)
"
```

### Step 5: Report to user

Success report:
```
DEPLOYMENT COMPLETE
===================
Agent:      <agent_name>
Target:     Vertex AI Agent Engine / Cloud Run
Environment: staging / production
Resource:   <resource_name_or_url>
Deployed:   <timestamp>

Evals at deploy: <pass_rate>%

To query:
  python scripts/query_agent.py --message "Hello"
```
