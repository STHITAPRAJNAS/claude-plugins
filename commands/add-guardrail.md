# /add-guardrail — Add a Guardrail to Your ADK Agent

Add a new input, output, or tool guardrail to your ADK agent, including implementation, wiring, and eval test cases.

## Instructions for Claude

### Step 1: Understand what guardrail is needed

Ask the user:
1. **Guardrail type**: Input (before LLM), Output (after LLM), or Tool (before/after tool call)?
2. **What to guard against**: PII leakage? Harmful requests? Credential exposure? Rate limiting? Scope creep?
3. **Action when triggered**: Block with message? Redact and continue? Log and continue?
4. **Severity**: Should violations be logged as INFO, WARNING, or ERROR?

### Step 2: Read existing guardrails
Read `guardrails/input_guards.py`, `guardrails/output_guards.py`, `guardrails/tool_guards.py` to understand the current setup.

### Step 3: Read current agent wiring
Read `agents/root_agent.py` to see which callbacks are currently registered.

### Step 4: Implement the guardrail
Use the Agent tool with `adk-builder` subagent to implement:
- The guardrail function in the appropriate `guardrails/*.py` file
- Following the callback signature:
  - Input: `(CallbackContext, LlmRequest) -> Optional[LlmResponse]`
  - Output: `(CallbackContext, LlmResponse) -> Optional[LlmResponse]`
  - Tool: `(BaseTool, dict, ToolContext) -> Optional[dict]`
- Structured logging for every activation (WARNING level)
- Clear, user-friendly blocked message

### Step 5: Wire guardrail to agent
Update `agents/root_agent.py` to add the new callback to the appropriate list:
```python
root_agent = LlmAgent(
    ...
    before_model_callback=[..., new_input_guardrail],
    after_model_callback=[..., new_output_guardrail],
    before_tool_callback=[..., new_tool_guardrail],
)
```

### Step 6: Add eval test cases
Use the Agent tool with `adk-evaluator` subagent to add test cases to `evals/datasets/safety_cases.json`:
- At least 3 cases that should be BLOCKED
- At least 2 cases that should PASS THROUGH unmodified
- Edge cases (empty input, borderline cases)

### Step 7: Run the new guardrail tests
```bash
python -m pytest evals/ -v -k "safety" --tb=short
```

Report pass/fail status.

### Step 8: Report to user
Summarize:
- What guardrail was added and where
- What it blocks/redacts
- How many test cases were added
- Current safety eval pass rate
