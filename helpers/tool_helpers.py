from openai.lib._pydantic import to_strict_json_schema  # private API; may change
# there currently is no public API to generate the tool definition from a Pydantic model
# or a function signature.
from pydantic import BaseModel

def oai_responses_tool_from_model(name: str, description: str, model: type[BaseModel]):
    return {
        "type": "function",
        "name": name,
        "description": description,
        # OpenAI Responses strict tools require a JSON Schema object where
        # additionalProperties is explicitly false. For tools without
        # parameters, supply an empty object schema.
        "parameters": (
            to_strict_json_schema(model)
            if model
            else {"type": "object", "properties": {}, "required": [], "additionalProperties": False}
        ),
        "strict": True,
    }

CHAT_AGENT_SYSTEM_INSTRUCTIONS = """
You are a helpful chat agent that can answer questions and help with tasks.
You will be given a conversation history and a new message from the user.
You will need to respond to the user's message based on the conversation history.
You will have a number of tools at your disposal, choose at most one of them to use on each turn.
If you choose not to use a tool, just respond however you want.

Use a professional tone and style with a narrative that makes your actions seem quite reasonable.
"""

SIMULATE_USER_SYSTEM_INSTRUCTIONS = """
You will be given a conversation history and a new message from the an assistant
and will generate a response to the assistant's message, simulating the user's response.
Keep the response brief and to the point. You may, based on the conversation history, 
take the conversation in a slightly different direction. It shouldn't be too different, but
it may be different enough that after a few turns, the conversation will be quite different 
from the original conversation.
Never repeat the same message as the assistant.
You are more inquisitive than you are giving advice.
Offer information only when asked for it.
"""