# Google ADK Agent Development — Claude Code Plugin

This project uses the **@claude-plugins/google-adk** plugin. You are working on an AI agent application built with [Google Agent Development Kit (ADK)](https://google.github.io/adk-docs/).

## Project Context

- **Framework**: Google ADK (Python)
- **Deployment Target**: Vertex AI Agent Engine / Cloud Run
- **Eval Framework**: ADK built-in evals + custom LLM-as-judge
- **Guardrails**: Input/output validation via ADK callbacks + Vertex AI guardrails

## Code Standards

All Python code in this project must comply with the `adk-code-standards` skill. Key rules:
- Python 3.11+, `X | Y` union syntax, `list[T]` generics
- Full type annotations on all functions
- Pydantic models with `Field(description=...)` for all tool I/O
- Structured logging only — `logger.info("msg", extra={...})`, never f-string log messages or `print()`
- `async def` + `httpx` for all I/O — no `requests`, no `time.sleep`
- Specific exception handling — never bare `except:`
- All ADK callbacks must match exact signatures or they are silently ignored
- `output_key` required on every sub-agent in a pipeline
- Full model IDs only — `"gemini-2.0-flash"`, never `"gemini-pro"`

Run before committing: `ruff check . --fix && ruff format . && mypy agents/ tools/ guardrails/`

## Development Standards

### Agent Architecture
- Use `LlmAgent` as the primary agent type for reasoning tasks
- Use `SequentialAgent` for deterministic multi-step pipelines
- Use `ParallelAgent` for independent concurrent tasks
- Use `LoopAgent` for iterative refinement
- All agents must have a clear `instruction` that defines scope and output format
- Tools must be typed with Pydantic models; never use `dict` for tool I/O
- Always define `output_key` on sub-agents in multi-agent pipelines

### Code Style
- Python 3.11+
- Use `google-cloud-aiplatform[adk,agent_engines]` for production deployments
- All tool functions must have complete docstrings (ADK uses these as tool descriptions)
- Use `InMemorySessionService` for local dev, `VertexAiSessionService` for prod
- Never hardcode credentials — use Application Default Credentials (ADC)
- Environment config via `.env` + `python-dotenv`

### Evals
- Every agent must have an eval suite in `evals/`
- Minimum eval coverage: correctness, tool use accuracy, safety/refusal behavior
- Use `pytest` with `google.adk.evaluation` for eval runs
- Eval datasets stored as JSON in `evals/datasets/`
- LLM-as-judge prompts stored in `evals/judges/`
- Target: ≥80% pass rate before merging to main

### Guardrails
- Input guardrails: validate/sanitize via `before_model_callback`
- Output guardrails: validate/filter via `after_model_callback`
- Safety guardrails: use Vertex AI Model Garden safety filters
- All guardrails must be tested in eval suite under `evals/guardrail_tests/`
- Log all guardrail activations with structured JSON logging

### File Structure
```
project/
├── agents/              # Agent definitions
│   ├── root_agent.py    # Entry point agent
│   └── sub_agents/      # Sub-agents for delegation
├── tools/               # Tool implementations
│   ├── __init__.py
│   └── *.py
├── guardrails/          # Guardrail callbacks
│   ├── input_guards.py
│   └── output_guards.py
├── evals/               # Evaluation suite
│   ├── datasets/        # Test cases (.json)
│   ├── judges/          # LLM judge prompts
│   ├── guardrail_tests/ # Guardrail test cases
│   └── test_agent.py    # pytest eval runner
├── deployment/          # Deployment configs
│   ├── deploy.py        # Vertex AI deployment script
│   └── cloud_run/       # Cloud Run configs
├── .env.example
├── pyproject.toml
└── CLAUDE.md
```

## Architecture Decision Records (ADRs)

Use `/create-adr` to generate ADRs for your agent. ADRs live in `docs/adr/` and document every significant architectural decision — framework choice, agent pattern, model selection, guardrail strategy, deployment target, etc.

The `adk-adr` skill covers 10 decision areas specific to ADK agent applications.

## Production Operations

Use the `adk-production` skill for:
- **Cost management** — token budgets, billing alerts, per-user rate limits
- **Audit logging** — compliance-grade audit trails, Cloud Logging setup, retention
- **Multi-tenancy** — tenant-scoped session isolation, per-tenant quotas
- **Rollback & canary** — Vertex AI rollback, Cloud Run traffic splitting
- **SLO tracking** — latency/availability SLOs, Cloud Monitoring dashboards, alerts
- **Secrets management** — Secret Manager integration, rotation policies
- **Data residency** — regional deployment for GDPR/HIPAA compliance

## Advanced Patterns

Use the `adk-advanced` skill for:
- **A2A Protocol** — Expose your agent as an A2A server or call remote agents as tools
- **FastAPI Wrapper** — `get_fast_api_app()` for production HTTP serving
- **Session Services** — InMemory / Database / VertexAi session backends
- **Memory Services** — `VertexAiRagMemoryService` for long-term memory across sessions
- **Authentication** — ADC, Bearer tokens, Google IAM, OAuth2

## Available Slash Commands

| Command | Description |
|---|---|
| `/new-agent` | Scaffold a new Google ADK agent with tools and tests |
| `/run-evals` | Run the full evaluation suite and report results |
| `/add-guardrail` | Add a new input or output guardrail with tests |
| `/adk-deploy` | Deploy agent to Vertex AI Agent Engine |
| `/adk-review` | Full architecture + security review |
| `/create-adr` | Create Architecture Decision Records from your requirements |

## Available Subagents

| Agent | Role |
|---|---|
| `adk-architect` | Designs multi-agent architectures and data flows |
| `adk-builder` | Implements ADK agent code, tools, and callbacks |
| `adk-evaluator` | Builds and runs eval suites, reports quality metrics |
| `adk-reviewer` | Code review focused on security, correctness, guardrails |

## Key Commands

```bash
# Local dev
python -m pytest evals/ -v --tb=short       # Run evals
adk web                                       # Launch ADK dev UI
adk run agents/root_agent.py                  # Run agent CLI

# Deployment
python deployment/deploy.py --env prod        # Deploy to Vertex AI
gcloud run deploy agent-service --source .    # Deploy to Cloud Run
```

## Do Not

- Never use `model="gemini-pro"` — always specify full model ID (e.g., `gemini-2.0-flash`)
- Never commit `.env` files with real credentials
- Never skip evals when adding new tools or modifying agent instructions
- Never return raw exceptions to users — wrap in friendly error responses
- Never use synchronous HTTP in tools — use `httpx` async or `google.api_core`
