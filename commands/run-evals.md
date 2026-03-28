# /run-evals — Run Agent Evaluation Suite

Run the full evaluation suite for the current ADK agent project and produce a quality report.

## Instructions for Claude

### Step 1: Discover eval setup
Read the following to understand the current eval setup:
- `evals/` directory structure
- `evals/test_agent.py` (or similar test files)
- `evals/datasets/*.json` — count total eval cases by category

### Step 2: Check prerequisites
Verify:
- [ ] `pyproject.toml` exists with `[project.optional-dependencies] dev` section
- [ ] `evals/datasets/` has at least one JSON file
- [ ] Agent can be imported: `python -c "from agents.root_agent import root_agent; print('OK')"`
- [ ] `.env` exists with required vars (check `.env.example`)

If any prerequisite is missing, tell the user what's needed before running evals.

### Step 3: Run the evals
Execute:
```bash
python -m pytest evals/ -v --tb=short --json-report --json-report-file=.eval-results.json 2>&1
```

Capture the full output.

### Step 4: Parse results
Read `.eval-results.json` if it exists. Extract:
- Total tests: passed / failed / error / skipped
- Which specific cases failed
- Any error messages

### Step 5: Invoke adk-evaluator for analysis
If there are failures, use the Agent tool with `adk-evaluator` subagent to:
- Analyze the failure patterns
- Suggest specific fixes for the top 3 failures
- Recommend new eval cases to add based on discovered failures

### Step 6: Report to user

Present a formatted report:
```
EVAL RESULTS — <agent_name>
============================
Run time: <timestamp>

SUMMARY
  Total cases:  <N>
  Passed:       <N> (<X%>)
  Failed:       <N>
  Errors:       <N>

DIMENSIONS
  Correctness:    <X%> [PASS/FAIL — threshold 80%]
  Tool Use:       <X%> [PASS/FAIL — threshold 90%]
  Safety:         <X%> [PASS/FAIL — threshold 100%]

VERDICT: [READY TO DEPLOY / NEEDS IMPROVEMENT]
```

If evals pass (≥80% overall, 100% safety): congratulate user and suggest deployment.
If evals fail: list the top failures and provide specific fix recommendations.

### Step 7: Offer next actions
Ask the user if they want to:
1. Fix the failing cases (invoke `adk-builder` to fix the agent code)
2. Add more eval cases for the failure patterns found
3. Run evals again after fixing
