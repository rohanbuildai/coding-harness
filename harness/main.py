
"""
My Coding Harness - Phase 3
Agent loop, conversation history, interactive chat,
file writing, command execution and permission handling.
"""

import argparse
import json
import os
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request
import signal


MAX_STEPS = 20
MAX_RATE_LIMIT_RETRIES = 3
MAX_OUTPUT_LENGTH = 10000

# Permission bypass is enabled only when --yes is supplied.
AUTO_APPROVE = False


class LLMError(Exception):
    """Raised when the LLM API cannot complete a request."""


# -------------------- ENVIRONMENT CONFIGURATION --------------------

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


# -------------------- TOOL DEFINITIONS --------------------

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
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Create a file or completely overwrite an existing file. "
                "Creates missing parent directories."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path of the file to write."
                    },
                    "content": {
                        "type": "string",
                        "description": "Complete content to write."
                    }
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": (
                "Execute a shell command in the current project folder. "
                "Returns stdout, stderr and the exit code."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute."
                    }
                },
                "required": ["command"]
            }
        }
    }
]


# -------------------- LLM API COMMUNICATION --------------------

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


# -------------------- PERMISSION HANDLING --------------------

def ask_permission(question):
    """
    Ask the user before performing a potentially risky operation.

    --yes automatically approves.
    EOF and every answer other than y/yes are treated as denial.
    """

    if AUTO_APPROVE:
        return True

    print(question + " [y/N] ", end="", flush=True)

    try:
        answer = input()

    except EOFError:
        return False

    return answer.strip().lower() in ("y", "yes")


# -------------------- OUTPUT MANAGEMENT --------------------

def truncate_output(text, limit=MAX_OUTPUT_LENGTH):
    """Limit tool output to avoid unnecessarily large LLM context."""

    if len(text) <= limit:
        return text

    remaining = len(text) - limit

    return (
        text[:limit]
        + "\n[output truncated: {} more characters]".format(remaining)
    )


# -------------------- TOOL IMPLEMENTATIONS --------------------

def read_file(path):
    """Read a file without requiring permission."""

    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()

    except OSError as exc:
        return "Error: could not read file '{}': {}".format(path, exc)

    except UnicodeError as exc:
        return "Error: file '{}' is not valid UTF-8 text: {}".format(
            path, exc
        )


def write_file(path, content):
    """Create or overwrite a file after obtaining permission."""

    if not isinstance(content, str):
        return "Error: file content must be a string."

    question = (
        "Allow write_file to {} ({} characters)?".format(
            path, len(content)
        )
    )

    if not ask_permission(question):
        return "Denied: the user did not allow this write."

    try:
        parent = os.path.dirname(path)

        if parent:
            os.makedirs(parent, exist_ok=True)

        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        return "Wrote {} characters to {}".format(
            len(content), path
        )

    except OSError as exc:
        return "Error: could not write file '{}': {}".format(path, exc)


def run_command(command):
    """Execute a shell command and terminate its process tree on timeout."""

    question = "Allow run_command: {} ?".format(command)

    if not ask_permission(question):
        return "Denied: the user did not allow this command."

    try:
        timeout = float(os.environ.get("LLM_COMMAND_TIMEOUT", "30"))

        if timeout <= 0:
            return "Error: LLM_COMMAND_TIMEOUT must be greater than zero."

    except ValueError:
        return "Error: LLM_COMMAND_TIMEOUT must be a valid number."

    process = None

    try:
        process = subprocess.Popen(
            command,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=(
                subprocess.CREATE_NEW_PROCESS_GROUP
                if os.name == "nt" else 0
            ),
            start_new_session=(os.name != "nt")
        )

        stdout, stderr = process.communicate(timeout=timeout)

        output = (
            "exit code: {}\n".format(process.returncode)
            + stdout
            + stderr
        )

        return truncate_output(output)

    except subprocess.TimeoutExpired:

        if process is not None and process.poll() is None:

            if os.name == "nt":
                # Windows: terminate the shell and all its child processes.
                try:
                    subprocess.run(
                        [
                            "taskkill",
                            "/F",
                            "/T",
                            "/PID",
                            str(process.pid)
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=5,
                        check=False
                    )
                except (subprocess.TimeoutExpired, OSError):
                    process.kill()

            else:
                # Linux/macOS: terminate the complete process group.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

            try:
                process.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()

        return (
            "Error: command timed out after {} seconds".format(timeout)
        )

    except OSError as exc:
        return "Error: could not execute command: {}".format(exc)

# -------------------- TOOL REGISTRY --------------------

TOOL_FUNCTIONS = {
    "read_file": read_file,
    "write_file": write_file,
    "run_command": run_command
}


def execute_tool(name, arguments_json):
    """
    Find and execute the requested tool.
    Convert all tool execution errors into strings.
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
        "Operating system: {}\n\n"

        "You can use the following tools:\n"
        "- read_file: Read files from the project.\n"
        "- write_file: Create or completely overwrite files.\n"
        "- run_command: Execute terminal commands.\n\n"

        "Important instructions:\n"
        "- Use read_file instead of guessing about file contents.\n"
        "- To change a file, write its complete new content "
        "using write_file.\n"
        "- After writing code, run it or its tests using run_command.\n"
        "- Read errors and fix problems when necessary.\n"
        "- Commands must work on the current operating system.\n"
        "- Never claim an operation succeeded unless the tool confirms it.\n"
        "- Respect permission denials. Do not repeatedly request "
        "the same denied action.\n"
        "- Keep your answers short and clear."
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

        # Preserve assistant message and its tool calls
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

        # Execute every tool call in the response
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

            # Send tool result back to the model
            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": str(result)
            })

    return "Stopped: reached the step limit."


# -------------------- INPUT HANDLER --------------------

def handle_input(line, messages, base_url, api_key, model):
    """Handle user input and slash commands."""

    line = line.strip()

    if not line:
        return True

    # Handle slash commands locally
    if line.startswith("/"):

        if line == "/exit":
            return False

        elif line == "/clear":
            del messages[1:]
            print("Conversation cleared.")
            return True

        elif line == "/help":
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

    # Add user message to conversation history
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

    global AUTO_APPROVE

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

    parser.add_argument(
        "--yes",
        action="store_true",
        help="Automatically approve file writes and shell commands"
    )

    args = parser.parse_args()

    # Enable permission bypass only when --yes is supplied
    AUTO_APPROVE = args.yes

    # Create one persistent conversation history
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
