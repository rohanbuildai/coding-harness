
import os

from permissions import ask_permission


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

    question = "Allow write_file to {} ({} characters)?".format(
        path,
        len(content)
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
            len(content),
            path
        )

    except OSError as exc:
        return "Error: could not write file '{}': {}".format(path, exc)
