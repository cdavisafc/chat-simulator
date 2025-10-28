import asyncio
import sys
import uuid

from temporalio.client import Client

from workflows.chat_agent_w_usersimulation import ChatAgentWithUserSimulationWorkflow
from temporalio.contrib.pydantic import pydantic_data_converter


VALID_COMMANDS = {"PAUSE", "SUMMARIZE", "STOP"}


async def main():
    client = await Client.connect(
        "localhost:7233",
        data_converter=pydantic_data_converter,
    )

    query = sys.argv[1] if len(sys.argv) > 1 else "Hello, how are you?"

    # Create (start) the workflow but do not wait for completion
    handle = await client.start_workflow(
        ChatAgentWithUserSimulationWorkflow.run,
        query,
        id=f"my-workflow-id-{uuid.uuid4()}",
        task_queue="chat-agent-python-task-queue",
    )

    print("Workflow started. Type PAUSE, SUMMARIZE, or STOP.")

    # Interactive loop for user commands
    while True:
        try:
            user_input = input("> ").strip()
        except EOFError:
            # Treat EOF as STOP
            user_input = "STOP"

        upper = user_input.upper()
        if upper not in VALID_COMMANDS:
            print("Invalid command. Valid options: PAUSE, SUMMARIZE, STOP")
            continue

        # Send the command via signal; if the workflow is not running then exit
        try:
            await handle.signal(ChatAgentWithUserSimulationWorkflow.user_command, upper)
        except Exception as e:
            print(f"Workflow not running; exiting. Details: {e}")
            break

        if upper == "STOP":
            break

    # Optionally wait for workflow result after STOP
    try:
        result = await handle.result()
        print(f"Result: {result}")
    except Exception as e:
        print(f"Workflow completed with error or was terminated: {e}")


if __name__ == "__main__":
    asyncio.run(main())
