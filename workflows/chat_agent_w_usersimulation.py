from temporalio import workflow
from datetime import timedelta


import json

from activities import openai_responses

with workflow.unsafe.imports_passed_through():
    from activities import get_weather_alerts
    from activities import random_stuff
    from helpers import tool_helpers

@workflow.defn
class ChatAgentWithUserSimulationWorkflow:
    @workflow.run
    async def run(self, input: str) -> str:
        # initialize state for user commands
        self._pending_commands = []

        input_list = [{"type": "message", "role": "user", "content": input}]

        while True:

            print(80 * "=")
            
            # Process any pending user commands
            while getattr(self, "_pending_commands", []):
                cmd = self._pending_commands.pop(0).upper()
                if cmd == "STOP":
                    return "Stopped by user"
                elif cmd == "SUMMARIZE":
                    # simple summary of conversation length
                    num_messages = len([m for m in input_list if m["type"] == "message"])
                    print(f"Summary: {num_messages} messages exchanged so far.")
                elif cmd == "PAUSE":
                    # brief pause to simulate pausing workflow progress
                    print(f"Simulating user stepping away from the computer")
                    await workflow.sleep(90)
                
            # consult the LLM
            result = await workflow.execute_activity(
                openai_responses.create,
                openai_responses.OpenAIResponsesRequest(
                    model="gpt-4o-mini",
                    instructions=tool_helpers.CHAT_AGENT_SYSTEM_INSTRUCTIONS,
                    input=input_list,
                    tools=[],
                ),
                start_to_close_timeout=timedelta(seconds=30),
            )

            # Record the assistant's response
            input_list.append({"type": "message", 
                            "role": "assistant", 
                            "content": result.output_text})
            print(f"Assistant: {result.output_text}")

            # simulate the user's response by asking the LLM to generate a response
            result = await workflow.execute_activity(
                openai_responses.create,
                openai_responses.OpenAIResponsesRequest(
                    model="gpt-4o-mini",
                    instructions=tool_helpers.SIMULATE_USER_SYSTEM_INSTRUCTIONS,
                    input=input_list,
                    tools=[],
                ),
                start_to_close_timeout=timedelta(seconds=30),
            )

            # Record the user's response
            input_list.append({"type": "message", 
                            "role": "user", 
                            "content": result.output_text})
            print(80 * "-")
            print(f"User: {result.output_text}")

            
        
            # if the result is a stop, return the result
            if result.output_text.find("STOP:") != -1:
                return result.output_text.split("STOP:")[1]
                
        return result

    @workflow.signal
    def user_command(self, command: str) -> None:
        # enqueue user command for handling within the run loop
        if not hasattr(self, "_pending_commands"):
            self._pending_commands = []
        self._pending_commands.append(command)

    async def _handle_function_call(self, item, result, input_list):
        # serialize the LLM output - the decision the LLM made to call a tool
        i = result.output[0]
        input_list += [
            i.model_dump() if hasattr(i, "model_dump") else i
        ]

        if item.name == "get_weather_alerts":

            result = await workflow.execute_activity(
                get_weather_alerts.get_weather_alerts,
                get_weather_alerts.GetWeatherAlertsRequest(state=json.loads(item.arguments)["state"]),
                start_to_close_timeout=timedelta(seconds=30),
            )

        elif item.name == "get_random_number":
            result = await workflow.execute_activity(
                random_stuff.get_random_number,
                start_to_close_timeout=timedelta(seconds=30),
            )

        # print the tool call result
        # print(f"Tool call result: {result}")
        print(f"Made a tool call to {item.name}")

        return result
 