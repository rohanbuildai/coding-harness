
"""
My Coding Harness - Phase 2
Agent loop, tool execution, conversation history and interactive chat mode.
"""

import argparse
import json
import os
import platform
import sys
import time
import urllib.error
import urllib.request


MAX_STEPS = 20
MAX_RATE_LIMIT_RETRIES = 3


class LLMError(Exception):
    """Raised when the LLM API cannot complete a request."""


def load_dotenv(path):
    """Load environment variables from a .env file."""
    if not os.path.exists(path):
        return

    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)

            os.environ.setdefault(
                key.strip(),
                value.strip().strip('"').strip("'")
            )


# Tools available to the model
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read a text file from the current project folder "
                "and return its contents."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the file."
                    }
                },
                "required": ["path"]
            }
        }
    }
]


def call_llm(base_url, api_key, model, messages, tools):
    """Send a request to the LLM API."""

    url = base_url.rstrip("/") + "/chat/completions"

    body = {
        "model": model,
        "messages": messages,
        "tools": tools
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + api_key,
            "User-Agent": "my-coding-harness/0.1"
        },
        method="POST"
    )

    for attempt in range(MAX_RATE_LIMIT_RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode(
                "utf-8", errors="replace"
            )

            if exc.code == 429 and attempt < MAX_RATE_LIMIT_RETRIES - 1:
                time.sleep(1)
                continue

            raise LLMError(
                "API error {}: {}".format(exc.code, error_body)
            )

        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            raise LLMError(
                "Could not reach the LLM server: {}".format(exc)
            )

        except json.JSONDecodeError as exc:
            raise LLMError(
                "The LLM server returned invalid JSON: {}".format(exc)
            )

    raise LLMError("API error 429: rate limit reached after retries.")


# -------------------- TOOL IMPLEMENTATION --------------------

def read_file(path):
    """Read a file from the current working directory."""

    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    except OSError as exc:
        return "Error: could not read file '{}': {}".format(path, exc)

    except UnicodeError as exc:
        return "Error: file '{}' is not valid UTF-8 text: {}".format(
            path, exc
        )


TOOL_FUNCTIONS = {
    "read_file": read_file
}


def execute_tool(name, arguments_json):
    """
    Execute a tool requested by the model.
    Tool errors are returned to the model instead of crashing the program.
    """

    try:
        if name not in TOOL_FUNCTIONS:
            return "Error: unknown tool '{}'".format(name)

        if isinstance(arguments_json, str):
            arguments = json.loads(arguments_json)

        elif isinstance(arguments_json, dict):
            arguments = arguments_json

        else:
            return "Error: tool arguments must be a JSON object."

        if not isinstance(arguments, dict):
            return "Error: tool arguments must be a JSON object."

        result = TOOL_FUNCTIONS[name](**arguments)

        return str(result)

    except Exception as exc:
        return "Error: {}".format(exc)


# -------------------- SYSTEM PROMPT --------------------

def build_system_prompt():
    """Build the system prompt for a new conversation."""

    return (
        "You are a coding assistant running in the user's terminal.\n"
        "Current working directory: {}\n"
        "Operating system: {}\n"
        "You can use tools to read files. Use tools instead of guessing "
        "about file contents.\n"
        "Keep your answers short and clear."
    ).format(
        os.getcwd(),
        platform.system()
    )


# -------------------- AGENT LOOP --------------------

def agent_loop(messages, base_url, api_key, model):
    """
    Continue calling the LLM until it provides a final answer
    or MAX_STEPS is reached.
    """

    for _ in range(MAX_STEPS):

        data = call_llm(
            base_url,
            api_key,
            model,
            messages,
            TOOLS
        )

        # Print token usage for every LLM request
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

        # Preserve the complete assistant message
        assistant_message = {
            "role": "assistant",
            "content": message.get("content")
        }

        if tool_calls:
            assistant_message["tool_calls"] = tool_calls

        messages.append(assistant_message)

        # No tool calls means the model has finished
        if not tool_calls:
            return message.get("content") or ""

        # Execute every tool call in this response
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

            # Send the tool result back to the model
            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": str(result)
            })

    return "Stopped: reached the step limit."


# -------------------- INPUT HANDLER --------------------

def handle_input(line, messages, base_url, api_key, model):
    """
    Handle user input and slash commands.
    Returns False when the user requests /exit.
    """

    line = line.strip()

    if not line:
        return True

    # Handle slash commands before calling the model
    if line.startswith("/"):

        command = line.split()[0]

        if command == "/exit" and line == "/exit":
            return False

        elif command == "/clear" and line == "/clear":
            del messages[1:]
            print("Conversation cleared.")
            return True

        elif command == "/help" and line == "/help":
            print(
                "Available commands:\n"
                "/help  - Show this help message\n"
                "/clear - Clear conversation history\n"
                "/exit  - Exit the program"
            )
            return True

        else:
            print("Unknown command: {}".format(line))
            return True

    # Normal user message
    messages.append({
        "role": "user",
        "content": line
    })

    answer = agent_loop(
        messages,
        base_url,
        api_key,
        model
    )

    if answer:
        print(answer)

    return True


# -------------------- MAIN FUNCTION --------------------

def main():

    # Load environment variables
    load_dotenv(".env")

    load_dotenv(
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..",
            ".env"
        )
    )

    base_url = os.environ.get("LLM_BASE_URL", "")
    api_key = os.environ.get("LLM_API_KEY", "")
    model = os.environ.get("LLM_MODEL", "")

    if not base_url or not api_key or not model:
        print(
            "Error: please set LLM_BASE_URL, LLM_API_KEY and LLM_MODEL "
            "(see .env.example).",
            file=sys.stderr
        )
        return 1

    parser = argparse.ArgumentParser(
        description="Terminal-based AI coding assistant"
    )

    parser.add_argument(
        "-p",
        metavar="PROMPT",
        default=None,
        help="Send one prompt and exit instead of starting interactive chat"
    )

    args = parser.parse_args()

    # One persistent conversation history
    messages = [
        {
            "role": "system",
            "content": build_system_prompt()
        }
    ]

    try:

        # One-shot mode
        if args.p is not None:
            handle_input(
                args.p,
                messages,
                base_url,
                api_key,
                model
            )
            return 0

        # Interactive chat mode
        while True:

            try:
                line = input("> ")

            except EOFError:
                break

            if not line.strip():
                continue

            should_continue = handle_input(
                line,
                messages,
                base_url,
                api_key,
                model
            )

            if not should_continue:
                break

        return 0

    except LLMError as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
