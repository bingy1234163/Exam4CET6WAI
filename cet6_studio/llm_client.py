"""Lightweight zero-dependency HTTP client for Kimi (Moonshot AI) with DeepSeek fallback."""

import json
import os
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_KIMI_BASE_URL = "https://api.moonshot.cn/v1"
DEFAULT_KIMI_MODEL = "kimi-k2.6"

DEFAULT_DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_DEEPSEEK_MODEL = "deepseek-chat"


def resolve_llm_config(model: Optional[str] = None) -> Optional[Tuple[str, str, str, str]]:
    """Resolve (provider, api_key, base_url, model) preferring Kimi, then DeepSeek."""
    kimi_key = (
        os.environ.get("KIMI_API_KEY", "").strip()
        or os.environ.get("MOONSHOT_API_KEY", "").strip()
    )
    if kimi_key:
        base_url = (
            os.environ.get("KIMI_BASE_URL", "").strip()
            or os.environ.get("MOONSHOT_BASE_URL", "").strip()
            or DEFAULT_KIMI_BASE_URL
        ).rstrip("/")
        chosen_model = (
            model
            or os.environ.get("KIMI_MODEL", "").strip()
            or os.environ.get("MOONSHOT_MODEL", "").strip()
            or DEFAULT_KIMI_MODEL
        )
        return ("kimi", kimi_key, base_url, chosen_model)

    deepseek_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if deepseek_key:
        base_url = (
            os.environ.get("DEEPSEEK_BASE_URL", "").strip() or DEFAULT_DEEPSEEK_BASE_URL
        ).rstrip("/")
        chosen_model = model or os.environ.get("DEEPSEEK_MODEL", "").strip() or DEFAULT_DEEPSEEK_MODEL
        return ("deepseek", deepseek_key, base_url, chosen_model)

    return None


def is_llm_configured() -> bool:
    return resolve_llm_config() is not None


def chat_completion(
    messages: List[Dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
    response_format_json: bool = False,
    timeout: int = 180,
) -> str:
    """Call Kimi (primary) or DeepSeek (fallback) /chat/completions and return assistant text."""
    resolved = resolve_llm_config(model=model)
    if not resolved:
        raise RuntimeError(
            "No LLM API key is set. Set KIMI_API_KEY (or MOONSHOT_API_KEY) for Kimi, "
            "or DEEPSEEK_API_KEY for DeepSeek, or use --mode offline."
        )
    provider, api_key, base_url, chosen_model = resolved

    effective_temp = temperature
    effective_max_tokens = max_tokens
    if provider == "kimi" and chosen_model.startswith(("kimi-k2.", "kimi-k3")):
        effective_temp = 1.0
        if effective_max_tokens is not None and effective_max_tokens < 2048:
            effective_max_tokens = 2048

    payload: Dict[str, Any] = {
        "model": chosen_model,
        "messages": messages,
        "temperature": effective_temp,
    }
    if effective_max_tokens is not None:
        payload["max_tokens"] = effective_max_tokens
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
    return str(data["choices"][0]["message"].get("content") or "")
