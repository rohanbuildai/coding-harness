
import subprocess
import os
import signal

from utils import truncate_output
from permissions import ask_permission


def run_command(command):
    """Execute a command and handle timeouts."""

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
