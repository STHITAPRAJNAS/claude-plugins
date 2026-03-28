# /new-agent — Scaffold a New Google ADK Agent

Scaffold a complete Google ADK agent project with the following components:
- Agent definition (`agents/root_agent.py`)
- Tool skeleton (`tools/`)
- Input/output guardrails (`guardrails/`)
- Eval dataset and test runner (`evals/`)
- Runner entry point (`main.py`)
- Project configuration (`pyproject.toml`, `.env.example`)

## Instructions for Claude

Ask the user for the following information if not already provided:

1. **Agent name** — What is this agent called? (e.g., `research_agent`, `data_extractor`)
2. **Agent purpose** — One sentence: what does this agent do?
3. **Agent type** — Single agent or multi-agent pipeline?
4. **Tools needed** — What external capabilities does it need? (search, code execution, database, HTTP APIs, etc.)
5. **Input/output format** — What does it receive and what should it return?
6. **Model preference** — `gemini-2.0-flash` (fast, default) or `gemini-2.0-pro` (complex reasoning)?

Once you have the answers, do the following:

### Step 1: Invoke adk-architect subagent
Use the Agent tool with `adk-architect` subagent to design the architecture based on the user's answers. Ask it to produce a full architecture spec.

### Step 2: Create directory structure
```
<agent_name>/
├── agents/
│   ├── __init__.py
│   └── root_agent.py
├── tools/
│   └── __init__.py
├── guardrails/
│   ├── __init__.py
│   ├── input_guards.py
│   └── output_guards.py
├── evals/
│   ├── datasets/
│   │   ├── correctness_cases.json
│   │   ├── tool_use_cases.json
│   │   └── safety_cases.json
│   └── test_agent.py
├── .env.example
├── pyproject.toml
└── CLAUDE.md
```

### Step 3: Invoke adk-builder subagent
Use the Agent tool with `adk-builder` subagent to implement all the code files based on the architecture spec.

### Step 4: Invoke adk-evaluator subagent
Use the Agent tool with `adk-evaluator` subagent to:
- Create a starter eval dataset (minimum 10 correctness cases, 5 tool use cases, 10 safety cases)
- Implement the pytest eval runner

### Step 5: Verify structure
Run:
```bash
python -c "from agents.root_agent import root_agent; print('Agent loaded:', root_agent.name)"
```

### Step 6: Report to user
Tell the user:
- What was created and where
- How to run the agent: `adk web` or `python main.py`
- How to run evals: `pytest evals/ -v`
- Next steps: add real tool implementations, expand eval dataset
