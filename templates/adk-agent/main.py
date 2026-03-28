"""Entry point for running the ADK agent locally."""
import asyncio
import os
import uuid
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from agents.root_agent import root_agent

load_dotenv()


async def run_interactive():
    """Run the agent in interactive CLI mode."""
    session_service = InMemorySessionService()
    runner = Runner(
        agent=root_agent,
        app_name="my_agent_local",
        session_service=session_service,
    )

    session_id = str(uuid.uuid4())
    user_id = "local_user"

    await session_service.create_session(
        app_name="my_agent_local",
        user_id=user_id,
        session_id=session_id,
    )

    print(f"Agent: {root_agent.name}")
    print(f"Model: {root_agent.model}")
    print("Type 'quit' to exit\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break

        if not user_input:
            continue

        content = types.Content(role="user", parts=[types.Part(text=user_input)])
        response_parts = []

        async for event in runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response() and event.content:
                for part in event.content.parts:
                    if hasattr(part, "text"):
                        response_parts.append(part.text)

        print(f"\nAgent: {''.join(response_parts)}\n")


if __name__ == "__main__":
    asyncio.run(run_interactive())
