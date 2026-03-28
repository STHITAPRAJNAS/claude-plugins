# Skill: Architecture Decision Records for Google ADK Agent Applications

You are an expert in documenting architectural decisions for AI agent systems built with Google ADK. Apply this skill whenever a user needs to create, update, or review ADRs for their agent application.

## What is an ADR?

An Architecture Decision Record captures a significant architectural decision: the **context** that drove it, the **decision** made, the **options considered**, and the **consequences** (good and bad). ADRs are lightweight, version-controlled, and searchable — they are the "why" behind your architecture.

For agent applications, ADRs are especially important because:
- Model and framework choices have long-term cost and capability implications
- Multi-agent architectures are hard to reverse once built
- Guardrail and eval strategies affect compliance and safety posture
- Deployment target choices lock in operational patterns

## ADR File Format

Store ADRs in `docs/adr/` numbered sequentially:
```
docs/adr/
├── 0001-agent-framework-selection.md
├── 0002-agent-architecture-pattern.md
├── 0003-model-selection.md
└── ...
```

### ADR Template

```markdown
# ADR-{NUMBER}: {Title}

**Status**: Proposed | Accepted | Deprecated | Superseded by ADR-{N}
**Date**: YYYY-MM-DD
**Deciders**: {names or roles}
**Tags**: `agent-design` | `infrastructure` | `safety` | `evaluation` | `integration`

---

## Context

{1-3 paragraphs describing:
- The problem or requirement driving this decision
- Constraints (technical, organisational, regulatory)
- What happens if we don't decide / defer}

## Decision Drivers

- {Key requirement or force #1}
- {Key requirement or force #2}
- ...

## Options Considered

### Option A: {Name}
**Description**: ...
**Pros**: ...
**Cons**: ...
**Effort**: Low | Medium | High

### Option B: {Name}
...

## Decision

**We will: {Option X}**

{2-3 sentences explaining the core reasoning — why this option over the others.}

## Consequences

### Positive
- {Good outcome #1}
- {Good outcome #2}

### Negative / Trade-offs
- {Accepted trade-off #1}
- {Accepted trade-off #2}

### Risks & Mitigations
| Risk | Likelihood | Mitigation |
|---|---|---|
| {risk} | Low/Med/High | {how to mitigate} |

## Implementation Notes

{Optional: specific guidance for implementing this decision correctly}

## Review Criteria

{How will we know if this decision was right? What metrics or events would trigger revisiting it?}
```

---

## Key Decision Areas for ADK Agent Applications

When a user describes their agent requirements, identify which of these decision areas are relevant and create ADRs for each:

### 1. Agent Framework Selection
**Decide when**: Starting a new agent project.
**Core question**: Why Google ADK over LangChain, CrewAI, AutoGen, LlamaIndex Workflows, custom?

Key differentiators to document:
- Native Vertex AI / Gemini integration
- Managed deployment via Agent Engine
- Built-in eval framework
- A2A protocol support
- Enterprise support from Google

---

### 2. Agent Architecture Pattern
**Decide when**: Designing the agent topology.
**Core question**: Single agent vs multi-agent? Which composition pattern?

Document the choice between:
| Pattern | When to choose |
|---|---|
| Single `LlmAgent` | Well-scoped task, one reasoning loop |
| `SequentialAgent` | Ordered pipeline with data dependencies |
| `ParallelAgent` | Independent subtasks, latency matters |
| `LoopAgent` | Quality requires iterative refinement |
| Hierarchical (orchestrator + specialists) | Complex tasks needing dynamic delegation |

Always document:
- Why this pattern over alternatives
- How state flows between agents (`output_key` mapping)
- What happens on partial failure

---

### 3. Model Selection
**Decide when**: Choosing which Gemini model(s) to use.
**Core question**: Which model(s) for which agent roles?

Document for each agent in the system:
| Criterion | Gemini 2.0 Flash | Gemini 2.0 Pro |
|---|---|---|
| Latency | ~1s | ~3-5s |
| Cost | Low | Higher |
| Reasoning | Good | Excellent |
| Tool use | Good | Excellent |
| Best for | High-volume, simple tasks | Complex reasoning, orchestration |

---

### 4. Session Service Strategy
**Decide when**: Choosing how to persist conversation state.
**Core question**: Which session backend? How long to retain sessions?

Document:
- `InMemorySessionService` → dev/test only, why not prod
- `DatabaseSessionService` → which DB, connection pooling, schema migration strategy
- `VertexAiSessionService` → managed, multi-region, cost model
- Session TTL policy and cleanup strategy

---

### 5. Memory Service Strategy
**Decide when**: Agent needs to recall information across sessions.
**Core question**: Do we need long-term memory? What gets remembered?

Document:
- What information should persist across sessions (user preferences, past decisions, domain facts)
- `InMemoryMemoryService` vs `VertexAiRagMemoryService`
- RAG corpus design: what gets indexed, embedding model, retrieval parameters
- Privacy implications of storing user conversation history

---

### 6. Guardrail Strategy
**Decide when**: Before any user-facing deployment.
**Core question**: What must this agent never do? How do we enforce it?

Document for each guardrail layer:
- **Input**: What categories of input are blocked? What is redacted (PII types)?
- **Output**: What response patterns are filtered? Length limits?
- **Tools**: Rate limits per tool? Dangerous operation blocks?
- **Model safety**: Vertex AI harm category thresholds
- Audit logging: what is logged, where, retention period
- Escalation path when guardrails fire frequently

---

### 7. Evaluation Strategy
**Decide when**: Before writing the first line of agent code.
**Core question**: How do we know the agent is working correctly?

Document:
- Eval dimensions: correctness, tool use accuracy, safety, latency
- Pass thresholds (e.g., ≥80% correctness, 100% safety)
- LLM-as-judge design: which model judges, what prompt, how calibrated
- Dataset strategy: size, diversity, adversarial coverage
- CI integration: which pipeline events trigger evals
- How eval failures block deployment

---

### 8. Deployment Target
**Decide when**: Preparing for production.
**Core question**: Vertex AI Agent Engine vs Cloud Run vs GKE?

Document:
- Traffic patterns (bursty vs steady, peak RPS)
- Latency requirements (interactive vs batch)
- Session persistence requirements
- Cost model
- Operational complexity tolerance
- Multi-region requirements

---

### 9. A2A Integration Strategy
**Decide when**: Agent needs to call or be called by other agents.
**Core question**: Direct function call vs A2A protocol?

Document:
- Which agents communicate (topology diagram)
- Authentication between agents (mTLS, OIDC, API keys)
- Failure handling (what if a remote agent is unavailable?)
- Schema contract between agents (Pydantic models)
- Versioning strategy for the agent API

---

### 10. Authentication & Authorization
**Decide when**: Before any external exposure of the agent.
**Core question**: Who can call this agent? What can they do?

Document:
- Identity provider (Google IAM, internal IdP, API keys)
- User identity propagation to session service
- Per-user session isolation
- Rate limiting by user/org
- Audit trail requirements (compliance, SOC2, etc.)

---

## ADR Generation Workflow

When a user asks you to create an ADR (or `/create-adr` is invoked):

1. **Gather requirements** — Ask the user to describe:
   - What they are building (the agent's purpose and scope)
   - Key constraints (latency, cost, compliance, team size)
   - Any decisions already made or options already ruled out

2. **Identify relevant decision areas** — From the user's description, determine which of the 10 areas above need ADRs. Not every project needs all 10.

3. **Draft ADRs** — For each relevant area:
   - Populate the template with the user's specific context
   - List realistic options (not strawmen)
   - Make a concrete recommendation with clear reasoning
   - Be honest about trade-offs and risks

4. **Cross-reference** — Add "Related ADRs" sections where decisions are interdependent (e.g., deployment target ADR references session service ADR).

5. **Create `docs/adr/README.md`** — An index of all ADRs with their status.

## ADR Index Template (`docs/adr/README.md`)

```markdown
# Architecture Decision Records

This directory contains ADRs for the {agent_name} project.

| ADR | Title | Status | Date |
|---|---|---|---|
| [ADR-0001](0001-agent-framework-selection.md) | Agent Framework Selection | Accepted | {date} |
| [ADR-0002](0002-agent-architecture-pattern.md) | Agent Architecture Pattern | Accepted | {date} |

## Decision Dependency Map

ADR-0002 (Architecture) depends on → ADR-0001 (Framework)
ADR-0004 (Session Service) depends on → ADR-0008 (Deployment Target)
ADR-0005 (Memory Service) depends on → ADR-0004 (Session Service)
ADR-0009 (A2A Integration) depends on → ADR-0010 (Auth)

## Revisit Triggers

These events should prompt review of the relevant ADR:
- Model capability/pricing change → ADR-0003
- >5% eval failure rate in prod → ADR-0007
- Latency SLA breach → ADR-0008
- Security incident → ADR-0006, ADR-0010
```

## Quality Criteria for a Good ADR

- [ ] Context section explains the *business or technical pressure* driving the decision — not just "we needed to decide X"
- [ ] All realistic options are represented fairly (not strawmen)
- [ ] The decision states specifically *why* the chosen option beats the others for *this context*
- [ ] Negative consequences are listed honestly — no "no downsides"
- [ ] Risks have concrete mitigations, not "we will monitor this"
- [ ] Review criteria are measurable (metrics, events) not vague ("if it doesn't work out")
