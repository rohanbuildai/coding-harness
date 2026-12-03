
import json

from file_tools import read_file, write_file
from command_tools import run_command
from skills import use_skill


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file from the current project folder.",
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
                "Create or overwrite a file. "
                "Creates missing parent directories."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path of the file."
                    },
                    "content": {
                        "type": "string",
                        "description": "Complete file content."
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
            "description": "Execute a shell command in the project folder.",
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
    },
    {
        "type": "function",
        "function": {
            "name": "use_skill",
            "description": (
                "Load a skill's full instructions when relevant "
                "to the user's task."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Name of the skill."
                    }
                },
                "required": ["name"]
            }
        }
    }
]


TOOL_FUNCTIONS = {
    "read_file": read_file,
    "write_file": write_file,
    "run_command": run_command,
}


def configure_tool_registry(skills):
    TOOL_FUNCTIONS["use_skill"] = (
        lambda name: use_skill(name, skills)
    )


def execute_tool(name, arguments_json):
    """Find and execute a tool requested by the model."""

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
