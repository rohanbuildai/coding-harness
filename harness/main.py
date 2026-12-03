
import argparse
import os
import sys

import config

from config import load_dotenv
from llm_client import LLMError
from skills import load_skills
from tool_registry import configure_tool_registry
from prompts import build_system_prompt
from chat import handle_input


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
        help="Send one prompt and exit instead of interactive chat"
    )

    parser.add_argument(
        "--yes",
        action="store_true",
        help="Automatically approve file writes and shell commands"
    )

    args = parser.parse_args()

    # Configure permissions
    config.AUTO_APPROVE = args.yes

    # Load skills and register tools
    skills = load_skills()
    configure_tool_registry(skills)

    # Initialize conversation
    messages = [
        {
            "role": "system",
            "content": build_system_prompt(skills)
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
                model,
                skills
            )
            return 0

        # Interactive mode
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
                model,
                skills
            )

            if not should_continue:
                break

        return 0

    except LLMError as exc:
        print("Error: {}".format(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
