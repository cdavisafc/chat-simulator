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
    async def _summarize_to_seed(self, input_list: list) -> list:
        summarize_result = await workflow.execute_activity(
            openai_responses.create,
            openai_responses.OpenAIResponsesRequest(
                model="gpt-4o-mini",
                instructions=(
                    "You are summarizing a multi-turn chat between a user and an assistant. "
                    "The summary should contain ONLY information that is in the conversation history."
                    "Write a concise, factual summary (5-8 bullet points) capturing goals, key facts, decisions, "
                    "open questions, and next steps. Avoid fluff."
                ),
                input=input_list,
                tools=[],
            ),
            start_to_close_timeout=timedelta(seconds=30),
        )
        summary_text = summarize_result.output_text
        return [{
            "type": "message",
            "role": "system",
            "content": f"Conversation summary (memory):\n{summary_text}",
        }]

    @workflow.run
    async def run(self, input: str, seed_messages: list | None = None) -> str:
        # initialize state for user commands
        self._pending_commands = []
        self._user_responding = True

        # initialize conversation history, optionally seeding with summary/context
        input_list = []
        if seed_messages:
            # copy to avoid mutating passed-in list
            input_list.extend(seed_messages)
        else:
            input_list.append({"type": "message", "role": "user", "content": input})

        # put a limiter on the number of turns (yup, I accidentally let this run for a while)
        turns_left = 30

        while True:

            print(80 * "=")
            
            # Process any pending user commands
            while getattr(self, "_pending_commands", []):
                cmd = self._pending_commands.pop(0).upper()
                if cmd == "STOP":
                    return "Stopped by user"
                elif cmd == "SUMMARIZE":
                    # Summarize the conversation and continue-as-new with that summary as seed
                    seed = await self._summarize_to_seed(input_list)
                    print(f"Continuing as new with conversation summary: {seed[0]['content']}")
                    # Start a new run specifying the registered workflow class and args list
                    await workflow.continue_as_new(workflow=ChatAgentWithUserSimulationWorkflow, args=[input, seed])
                elif cmd == "PAUSE":
                    # brief pause to simulate pausing workflow progress
                    print(f"Simulating user stepping away from the computer")
                    self._user_responding = False
                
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
            # if the user is idle, sieze the moment of inactivity to summarize the conversation and continue-as-new
            try:
                await workflow.wait_condition(lambda: self._user_responding,
                                    timeout=timedelta(seconds=60))
                if self._user_responding:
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
            except Exception:
                # sieze the moment of inactivity to summarize the conversation and continue-as-new
                seed = await self._summarize_to_seed(input_list)
                print(f"Continuing as new with conversation summary: {seed[0]['content']}")
                # Start a new run specifying the registered workflow class and args list
                self._user_responding = True
                await workflow.continue_as_new(workflow=ChatAgentWithUserSimulationWorkflow, args=[input, seed])
                

            # Record the user's response
            input_list.append({"type": "message", 
                            "role": "user", 
                            "content": result.output_text})
            print(80 * "-")
            print(f"User: {result.output_text}")

            
        
            # if the result is a stop, return the result
            if result.output_text.find("STOP:") != -1:
                return result.output_text.split("STOP:")[1]

            # decrement the turns left
            turns_left -= 1
            if turns_left <= 0:
                print("Turn limit reached - stopping workflow")
                return "Turn limit reached - stopping workflow"
                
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
 