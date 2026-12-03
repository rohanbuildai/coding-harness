
import config


def ask_permission(question):
    """Ask permission before potentially risky operations."""

    if config.AUTO_APPROVE:
        return True

    print(question + " [y/N] ", end="", flush=True)

    try:
        answer = input()
    except EOFError:
        return False

    return answer.strip().lower() in ("y", "yes")
