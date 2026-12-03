
import sys

from config import MAX_STEPS
from llm_client import call_llm, LLMError
from tool_registry import TOOLS, execute_tool


def agent_loop(messages, base_url, api_key, model):
    """Call the LLM until a final answer or step limit."""

    for _ in range(MAX_STEPS):

        data = call_llm(
            base_url,
            api_key,
            model,
            messages,
            TOOLS
        )

        usage = data.get("usage") or {}

        print(
            "[tokens: {} in, {} out]".format(
                usage.get("prompt_tokens", 0),
                usage.get("completion_tokens", 0)
            ),
            file=sys.stderr
        )

        try:
            message = data["choices"][0]["message"]

        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(
                "Unexpected response from the LLM API: {}".format(exc)
            )

        tool_calls = message.get("tool_calls") or []

        assistant_message = {
            "role": "assistant",
            "content": message.get("content")
        }

        if tool_calls:
            assistant_message["tool_calls"] = tool_calls

        messages.append(assistant_message)

        if not tool_calls:
            return message.get("content") or ""

        for tool_call in tool_calls:

            try:
                function = tool_call["function"]
                name = function["name"]
                arguments = function.get("arguments", "{}")
                call_id = tool_call["id"]

            except (KeyError, TypeError) as exc:
                raise LLMError(
                    "Malformed tool call from the model: {}".format(exc)
                )

            print(
                "  -> {}({})".format(name, arguments),
                file=sys.stderr
            )

            result = execute_tool(name, arguments)

            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": str(result)
            })

    return "Stopped: reached the step limit."
