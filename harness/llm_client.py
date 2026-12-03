
import json
import time
import urllib.error
import urllib.request

from config import MAX_RATE_LIMIT_RETRIES


class LLMError(Exception):
    """Raised when the LLM API cannot complete a request."""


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
                return json.loads(response.read().decode("utf-8"))

        except urllib.error.HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="replace")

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
