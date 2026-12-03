import os
import re
from pathlib import Path

SKILLS = {}

def split_frontmatter(text):
    """Separate skill metadata from its instructions."""

    if not text.startswith("---"):
        return {}, text

    parts = text.split("---", 2)

    if len(parts) < 3:
        return {}, text

    header_text = parts[1]
    instructions = parts[2].lstrip("\r\n")

    header = {}

    for line in header_text.splitlines():
        if ":" not in line:
            continue

        key, value = line.split(":", 1)
        header[key.strip()] = value.strip()

    return header, instructions


def load_skills():
    """Discover and load skills from the skills directory."""

    skills = {}
    skills_dir = Path("skills")

    if not skills_dir.is_dir():
        return skills

    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):

        try:
            raw_text = skill_file.read_text(encoding="utf-8")

            header, instructions = split_frontmatter(raw_text)

            name = header.get("name") or skill_file.parent.name
            description = header.get("description", "")

            skills[name] = {
                "name": name,
                "description": description,
                "instructions": instructions,
                "folder": skill_file.parent.as_posix()
            }

        except (OSError, UnicodeError):
            continue

    return skills


def render_skill(skill, arguments=""):
    """Prepare skill instructions for the LLM."""

    instructions = skill["instructions"]

    if "$ARGUMENTS" in instructions:
        instructions = instructions.replace(
            "$ARGUMENTS",
            arguments
        )

    elif arguments:
        instructions += "\n\nARGUMENTS: " + arguments

    return (
        "Skill folder: "
        + skill["folder"]
        + "\n\n"
        + instructions
    )


def use_skill(name, skills=None):
    skills = SKILLS if skills is None else skills

    if name not in skills:
        available = ", ".join(skills.keys()) or "none"
        return (
            "Error: unknown skill '{}'. "
            "Available skills: {}".format(name, available)
        )

    return render_skill(skills[name])
