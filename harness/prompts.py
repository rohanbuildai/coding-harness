
import os
import platform


def build_system_prompt(skills=None):
    """Build system prompt with available skill descriptions."""

    skills = skills or {}

    skills_text = ""

    if skills:
        skills_text = "\nAvailable skills:\n"

        for name, skill in skills.items():
            skills_text += "- {}: {}\n".format(
                name,
                skill["description"]
            )

    return (
        "You are a coding assistant running in the user's terminal.\n"
        "Current working directory: {}\n"
        "Operating system: {}\n\n"

        "Available tools:\n"
        "- read_file: Read project files.\n"
        "- write_file: Create or overwrite files.\n"
        "- run_command: Execute terminal commands.\n"
        "- use_skill: Load reusable skill instructions.\n\n"

        "Important instructions:\n"
        "- Use read_file instead of guessing about file contents.\n"
        "- Use write_file to create or modify files.\n"
        "- Use run_command to execute code and tests.\n"
        "- Ask permission through the tools when required.\n"
        "- Respect permission denials.\n"
        "- Use use_skill when an available skill is relevant.\n"
        "- Never claim an operation succeeded unless confirmed.\n\n"

        "{}\n"
        "Keep your answers short and clear."
    ).format(
        os.getcwd(),
        platform.system(),
        skills_text
    )
