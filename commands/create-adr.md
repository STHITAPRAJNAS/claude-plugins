# /create-adr — Create Architecture Decision Records for Your ADK Agent

Generate one or more ADRs based on your agent's requirements. Produces well-reasoned, decision-ready documents in `docs/adr/`.

## Instructions for Claude

### Step 1: Gather requirements

If the user has not already described their agent, ask:

1. **What does the agent do?** (one paragraph — purpose, users, key workflows)
2. **What are the hard constraints?**
   - Latency requirements (e.g., <2s p99 response)
   - Cost sensitivity (low-volume vs high-volume)
   - Compliance requirements (HIPAA, SOC2, GDPR, internal data classification)
   - Team size and operational capability
3. **Which decisions are already made?** (e.g., "we're deploying on GCP", "we must use Gemini")
4. **Which decisions are open?** Or just ask: "What are you unsure about?"
5. **Is this a new project or an existing one needing documentation?**

If the user has already described their requirements elsewhere in the conversation, do NOT ask again — extract the information from context.

### Step 2: Identify which ADRs to create

Based on the requirements, determine which of these are needed. Create ADRs only for decisions that are:
- Non-trivial (not obvious given the constraints)
- Consequential (hard to reverse, or with significant cost/risk trade-offs)
- Actually undecided or worth documenting even if decided

| ADR | Create when |
|---|---|
| Framework Selection | Not using ADK by default, or need to justify ADK choice |
| Architecture Pattern | Multi-agent system, OR requirements suggest non-obvious pattern |
| Model Selection | Multiple models in the system, OR cost/latency requirements are tight |
| Session Service | Any persistent conversation state required |
| Memory Service | Agent needs cross-session recall |
| Guardrail Strategy | User-facing agent, OR handles sensitive data |
| Evaluation Strategy | Always — every agent needs an eval strategy ADR |
| Deployment Target | Moving to production |
| A2A Integration | Agent calls or is called by other agents |
| Authentication | External-facing agent or multi-tenant |

### Step 3: Check existing ADRs

```bash
ls docs/adr/ 2>/dev/null || echo "No existing ADRs"
```

If ADRs exist, read them to avoid duplication and ensure consistency with prior decisions.

### Step 4: Determine next ADR number

```bash
ls docs/adr/*.md 2>/dev/null | grep -oP '\d{4}' | sort -n | tail -1
```

Start numbering from the next available number (default: 0001).

### Step 5: Create docs/adr/ directory

```bash
mkdir -p docs/adr
```

### Step 6: Draft each ADR

For each identified ADR, create a file `docs/adr/{NNNN}-{kebab-case-title}.md`.

Use the template from the `adk-adr` skill. For each ADR:

- **Be specific to this user's context** — generic ADRs are useless. Use the actual agent name, actual constraints, actual team context.
- **List 2-4 realistic options** — include the option not chosen with honest pros/cons.
- **Make a concrete recommendation** — do not write "the team should decide." Pick the best option given the stated constraints and explain why.
- **Be honest about negatives** — every option has downsides. Name them.
- **Cross-reference related ADRs** — add a "Related ADRs" line at the bottom.

### Step 7: Create the ADR index

Create or update `docs/adr/README.md` with a table of all ADRs and a dependency map.

### Step 8: Report to user

Summarise what was created:

```
ADRs created for: {agent_name}
================================
docs/adr/
  0001-agent-framework-selection.md    [Accepted]
  0002-agent-architecture-pattern.md   [Accepted]
  0003-model-selection.md              [Accepted]
  0004-guardrail-strategy.md           [Accepted]
  0005-evaluation-strategy.md          [Accepted]
  README.md                            [Index]

Key decisions documented:
  - Framework: Google ADK (over LangChain) — native Vertex AI, Agent Engine deployment
  - Architecture: SequentialAgent pipeline — 3 stages (analyze → research → synthesize)
  - Models: Flash for sub-agents, Pro for orchestrator
  - Guardrails: PII redaction + policy block on input; credential scrub on output
  - Evals: pytest + LLM-as-judge, ≥80% correctness, 100% safety, CI-gated

Skipped (not applicable):
  - Session Service ADR — using InMemory for now (revisit before production)
  - A2A Integration ADR — no cross-agent calls in current scope

To review: open docs/adr/README.md
```

### Step 9: Offer follow-up

Ask the user if they want to:
- Dive deeper into any specific ADR
- Create ADRs for additional decision areas
- Generate implementation tasks from the ADRs (hand off to `adk-builder`)
- Set up an ADR review process (who approves, when to revisit)
