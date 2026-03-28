# /adk-review — Full ADK Architecture & Security Review

Perform a comprehensive review of the ADK agent codebase covering architecture, security, guardrails, eval coverage, and production readiness.

## Instructions for Claude

### Step 1: Discover the codebase
Read all relevant files:
- `agents/` — all agent definitions
- `tools/` — all tool implementations
- `guardrails/` — all callback implementations
- `evals/datasets/` — eval dataset files
- `evals/test_*.py` — eval test runners
- `pyproject.toml` — dependencies
- `.env.example` — required configuration

### Step 2: Invoke adk-reviewer subagent
Use the Agent tool with `adk-reviewer` subagent to perform a thorough code review covering:
- Security vulnerabilities (credentials, injection, SSRF)
- Guardrail completeness and correctness
- ADK pattern correctness (output_key, callback signatures, etc.)
- Eval coverage gaps
- Production readiness

### Step 3: Count eval coverage
Analyze `evals/datasets/` JSON files and count:
- Total eval cases
- Cases by tag/category
- Safety/refusal case count (must be ≥ 10)
- Tool use cases per tool

### Step 4: Check dependency security
```bash
# Check for known vulnerabilities
pip-audit --desc 2>/dev/null || echo "pip-audit not installed"

# Check for outdated critical deps
pip list --outdated 2>/dev/null | grep -E "google-cloud-aiplatform|pydantic|fastapi"
```

### Step 5: Produce consolidated review report

```
ADK CODEBASE REVIEW
===================
Date:    <date>
Scope:   <list of files reviewed>

SECURITY
  Status: [PASS / FAIL]
  Issues: [count by severity]

GUARDRAILS
  Input guardrails:  [configured / missing]
  Output guardrails: [configured / missing]
  Tool guardrails:   [configured / missing]
  Safety settings:   [configured / missing]
  Status: [PASS / FAIL]

EVAL COVERAGE
  Total cases:    <N>
  Safety cases:   <N> [PASS if ≥10 / FAIL]
  Tool coverage:  <tool_name>: <N> cases
  Status: [PASS / FAIL]

ADK PATTERNS
  output_key on all sub-agents: [YES / NO]
  Callback signatures correct:  [YES / NO]
  Pydantic for tool I/O:        [YES / NO]
  Status: [PASS / FAIL]

PRODUCTION READINESS
  Health endpoint:    [YES / NO]
  Structured logging: [YES / NO]
  Error handling:     [PASS / NEEDS WORK]
  Status: [PASS / FAIL]

CRITICAL ISSUES (must fix before deploy):
  [list]

HIGH ISSUES (must fix before production):
  [list]

OVERALL VERDICT: [APPROVED / CHANGES REQUIRED / BLOCKED]
```

### Step 6: Offer to fix issues
For each CRITICAL or HIGH issue found, offer to:
- Fix it immediately using `adk-builder`
- Add a test case for it using `adk-evaluator`
