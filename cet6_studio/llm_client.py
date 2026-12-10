"""Lightweight zero-dependency OpenAI-compatible HTTP client."""

import json
import os
import urllib.request
from typing import Any, Dict, List, Optional


def is_llm_configured() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY", "").strip())


def chat_completion(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.7,
    response_format_json: bool = False,
    timeout: int = 180,
) -> str:
    """Call an OpenAI-compatible /chat/completions endpoint and return assistant text."""
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Set OPENAI_API_KEY (and optionally OPENAI_BASE_URL / OPENAI_MODEL) "
            "or use --mode offline."
        )
    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    chosen_model = model or os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")

    payload: Dict[str, Any] = {
        "model": chosen_model,
        "messages": messages,
        "temperature": temperature,
    }
    if response_format_json:
        payload["response_format"] = {"type": "json_object"}

    req = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"])
