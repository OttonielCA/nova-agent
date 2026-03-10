"""
lib/llm_client.py — Shared OpenRouter LLM wrapper for all Nova phases.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import config
import lib.logger as log

try:
    import requests
except ImportError:
    raise ImportError("requests is required: pip install requests")


def call(
    prompt: str,
    system: str = "",
    max_tokens: int = 500,
    model: str = "anthropic/claude-haiku-4.5",
) -> str:
    """
    Send a prompt to OpenRouter and return the response text.

    Args:
        prompt: User message content.
        system: Optional system message (omitted if empty string).
        max_tokens: Maximum tokens in the response.
        model: OpenRouter model ID. Default is Haiku (fast/cheap).
               Override with 'anthropic/claude-sonnet-4-6' for complex tasks.

    Returns:
        Stripped response text.

    Raises:
        RuntimeError: After exhausting 3 retries.
    """
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.OPENROUTER_API_KEY_NOVA}",
        "Content-Type": "application/json",
    }

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": messages,
    }

    max_retries = 3
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.post(url, headers=headers, json=body, timeout=60)
        except requests.RequestException as exc:
            log.error("LLM request failed", attempt=attempt, error=str(exc))
            raise RuntimeError(f"LLM request exception: {exc}") from exc

        if response.status_code == 200:
            try:
                content = response.json()["choices"][0]["message"]["content"].strip()
                return content
            except (KeyError, IndexError) as exc:
                raise RuntimeError(f"Unexpected LLM response shape: {response.text[:200]}") from exc

        if response.status_code == 429:
            log.warning(
                "LLM rate limited — backing off 30s",
                attempt=attempt,
                model=model,
            )
            if attempt < max_retries:
                time.sleep(30)
                continue
            raise RuntimeError(f"LLM rate limit after {max_retries} attempts")

        # Any other non-200 — fail immediately
        log.error(
            "LLM non-200 response",
            status=response.status_code,
            body=response.text[:300],
        )
        raise RuntimeError(f"LLM returned HTTP {response.status_code}: {response.text[:200]}")

    raise RuntimeError(f"LLM call failed after {max_retries} attempts")
