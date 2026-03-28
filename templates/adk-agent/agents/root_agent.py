"""Root agent definition.

Replace the instruction, tools, and model with your actual agent configuration.
See the adk-dev skill for patterns and examples.
"""
import os
from google.adk.agents import LlmAgent
from guardrails.input_guards import input_safety_guardrail, max_turns_guardrail
from guardrails.output_guards import output_safety_guardrail

root_agent = LlmAgent(
    name="my_agent",
    model=os.environ.get("AGENT_MODEL", "gemini-2.0-flash"),
    description="A helpful AI assistant.",  # Used by orchestrator agents to decide when to delegate
    instruction="""You are a helpful AI assistant.

Your capabilities:
- [Describe what this agent can do]

Your constraints:
- Only answer questions related to [your domain]
- Always cite sources when using search
- If you cannot help with something, say so clearly

Output format:
- Keep responses concise and actionable
- Use markdown formatting for structured content
""",
    tools=[
        # Add your tools here
        # e.g., google_search, my_custom_tool
    ],
    # Input guardrails — runs before every LLM call
    before_model_callback=[
        input_safety_guardrail,
        max_turns_guardrail,
    ],
    # Output guardrails — runs after every LLM call
    after_model_callback=[
        output_safety_guardrail,
    ],
)
