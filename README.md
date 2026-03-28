# @claude-plugins/google-adk

A Claude Code plugin for building production-grade AI agent applications with **Google Agent Development Kit (ADK)**.

Includes skills, subagents, slash commands, hooks, and starter templates for:
- Multi-agent architectures
- Evals and quality measurement
- Input/output guardrails
- A2A (Agent-to-Agent) protocol
- FastAPI serving
- Session and memory services
- Deployment to Vertex AI Agent Engine and Cloud Run

---

## Installation

Claude Code has a native plugin system — no npm installer needed.

### Step 1: Add the marketplace (once per machine)
```
/plugin marketplace add sthitaprajnas/claude-plugins
```

### Step 2: Install the plugin
```
/plugin install google-adk@sthitaprajnas
```

### Enterprise (private Git server)
```
/plugin marketplace add https://git.company.com/ai-platform/claude-plugins
/plugin install google-adk@ai-platform
```

### Direct install (no marketplace)
```
/plugin install https://github.com/sthitaprajnas/claude-plugins
```

### Uninstall
```
/plugin uninstall google-adk
```

---

## What Gets Installed

```
~/.claude/  (global) or .claude/  (project)
├── skills/
│   ├── adk-dev.md          # Core ADK agent development patterns
│   ├── adk-evals.md        # Evaluation framework and LLM-as-judge
│   ├── adk-guardrails.md   # Input/output/tool guardrail patterns
│   ├── adk-deploy.md       # Vertex AI and Cloud Run deployment
│   └── adk-advanced.md     # A2A, FastAPI, sessions, memory, auth
├── agents/
│   ├── adk-architect.md    # Multi-agent architecture designer
│   ├── adk-builder.md      # Agent code implementer
│   ├── adk-evaluator.md    # Eval suite builder and runner
│   └── adk-reviewer.md     # Security + code reviewer
└── commands/
    ├── new-agent.md         # /new-agent
    ├── run-evals.md         # /run-evals
    ├── add-guardrail.md     # /add-guardrail
    ├── adk-deploy.md        # /adk-deploy
    └── adk-review.md        # /adk-review

./  (project root)
├── CLAUDE.md               # Project instructions for Claude
└── adk-templates/          # Starter code templates
    ├── adk-agent/          # Full agent project template
    │   ├── agents/
    │   ├── tools/
    │   ├── guardrails/
    │   ├── a2a_server/     # A2A protocol server
    │   ├── a2a_client/     # A2A protocol client
    │   ├── main.py         # Interactive CLI runner
    │   ├── serve.py        # FastAPI production server
    │   └── pyproject.toml
    └── eval-suite/         # Eval dataset and test runner templates
```

---

## Slash Commands

| Command | Description |
|---|---|
| `/new-agent` | Scaffold a complete ADK agent with tools, guardrails, and evals |
| `/run-evals` | Run the eval suite and produce a quality report |
| `/add-guardrail` | Add an input, output, or tool guardrail with tests |
| `/adk-deploy` | Deploy to Vertex AI Agent Engine or Cloud Run |
| `/adk-review` | Full architecture, security, and eval coverage review |
| `/create-adr` | Generate Architecture Decision Records from your requirements |

## Subagents

| Agent | Invoke with | Description |
|---|---|---|
| `adk-architect` | Agent tool | Designs multi-agent architectures |
| `adk-builder` | Agent tool | Implements ADK agent code |
| `adk-evaluator` | Agent tool | Builds and runs eval suites |
| `adk-reviewer` | Agent tool | Security + code review |

---

## Skills Reference

Skills are injected into Claude's context when you reference them:

| Skill | Topics Covered |
|---|---|
| `adk-dev` | Agent types, tools, session state, runner setup, patterns |
| `adk-evals` | Eval datasets, LLM-as-judge, pytest runner, CI integration |
| `adk-guardrails` | Input/output/tool callbacks, PII redaction, safety filters |
| `adk-deploy` | Vertex AI Agent Engine, Cloud Run, Dockerfile, IAM |
| `adk-advanced` | A2A server/client, `get_fast_api_app`, session/memory services, auth |
| `adk-production` | Cost management, audit logging, multi-tenancy, rollback, SLO, secrets |
| `adk-adr` | Architecture Decision Records for 10 key ADK decision areas |
| `adk-code-standards` | Python 3.11+ standards + ADK formatting conventions enforced project-wide |

---

## Quick Start

```bash
# 1. Start a new project
mkdir my-agent && cd my-agent
claude  # Opens Claude Code
```

```
# 2. In Claude Code — install plugin (first time only):
/plugin marketplace add sthitaprajnas/claude-plugins
/plugin install google-adk@sthitaprajnas

# 3. Scaffold your agent:
# /new-agent

# 4. Set up environment
cp adk-templates/adk-agent/.env.example .env
# Edit .env with your GCP project details

# 5. Install Python dependencies
pip install -e ".[dev]"

# 6. Run locally
adk web

# 7. Run evals
# /run-evals

# 8. Deploy
# /adk-deploy
```

---

## Enterprise Configuration

### Private Registry
```bash
# .npmrc in project root or ~/.npmrc
registry=https://your-registry.company.com
@claude-plugins:registry=https://your-registry.company.com
```

### Proxy / Air-gapped Environments
```bash
# Install from local tarball
npm pack @claude-plugins/google-adk
npx ./claude-plugins-google-adk-1.0.0.tgz install
```

### Pinning a Version
```bash
npx @claude-plugins/google-adk@1.0.0 install
```

---

## Repository

https://github.com/sthitaprajnas/claude-plugins
