
import os

# Agent configuration
MAX_STEPS = 20
MAX_RATE_LIMIT_RETRIES = 3
MAX_OUTPUT_LENGTH = 10000

# Permission configuration
AUTO_APPROVE = False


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
