"""
One place that talks to the LLM. Every agent calls generate() from here —
nothing else in the codebase should import ollama/anthropic/openai directly.
This is what makes swapping providers later a one-file change.
"""

import json

import httpx

from app.config import get_settings

settings = get_settings()


def generate(prompt: str, system: str = "") -> str:
    """Send a prompt, get back raw text. Provider chosen via LLM_PROVIDER env var."""
    if settings.llm_provider == "ollama":
        return _generate_ollama(prompt, system)
    raise NotImplementedError(
        f"Provider '{settings.llm_provider}' not wired yet. "
        "Add it here when you're ready to use a paid API."
    )


def _generate_ollama(prompt: str, system: str) -> str:
    url = f"{settings.ollama_base_url}/api/generate"
    payload = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "system": system,
        "stream": False,
    }
    with httpx.Client(timeout=httpx.Timeout(300.0, connect=10.0)) as client:
        response = client.post(url, json=payload)
        response.raise_for_status()
        return response.json()["response"]


def generate_json(prompt: str, system: str = "") -> dict:
    """Same as generate(), but parses the response as JSON. Raises if malformed."""
    raw = generate(prompt, system)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"LLM did not return valid JSON: {raw[:200]}") from e
