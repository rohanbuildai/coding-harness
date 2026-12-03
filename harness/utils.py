
from config import MAX_OUTPUT_LENGTH


def truncate_output(text, limit=MAX_OUTPUT_LENGTH):
    """Limit tool output to avoid unnecessarily large LLM context."""

    if len(text) <= limit:
        return text

    remaining = len(text) - limit

    return (
        text[:limit]
        + "\n[output truncated: {} more characters]".format(remaining)
    )
