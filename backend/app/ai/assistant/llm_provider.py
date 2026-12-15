"""One OpenAI-compatible chat call. No provider SDK is required."""

from __future__ import annotations

import json

import httpx

from app.ai.errors import IntegrationError
from app.core.configuration import settings

NOT_CONFIGURED = (
    "The purchasing assistant is not configured. Set ASSISTANT_PROVIDER, ASSISTANT_MODEL, "
    "and ASSISTANT_API_KEY in the API environment. Ollama does not need a key. "
    "No purchase quantity was calculated."
)


def provider_config() -> dict:
    provider = (settings.assistant_provider or "").strip().lower()
    model = (settings.assistant_model or "").strip()
    base_url = (settings.assistant_base_url or "").strip().rstrip("/")
    api_key = (settings.assistant_api_key or "").strip()
    if provider == "openai" and not base_url:
        base_url = "https://api.openai.com/v1"
    if provider == "ollama" and not base_url:
        base_url = "http://127.0.0.1:11434/v1"
    if provider not in {"openai", "ollama", "compatible"} or not model or not base_url:
        raise IntegrationError(503, NOT_CONFIGURED)
    if provider != "ollama" and not api_key:
        raise IntegrationError(503, NOT_CONFIGURED)
    return {"provider": provider, "model": model, "base_url": base_url, "api_key": api_key}


def _safe_provider_message(body: str, api_key: str) -> str:
    text = body or ""
    if api_key:
        text = text.replace(api_key, "")
    try:
        message = json.loads(text).get("error", {}).get("message")
    except (json.JSONDecodeError, AttributeError):
        message = ""
    if not isinstance(message, str):
        return ""
    return message.strip()[:240]


def complete(messages: list[dict], tools: list[dict]) -> dict:
    """Return the assistant text or the tool calls from one response."""
    config = provider_config()
    headers = {"Content-Type": "application/json"}
    if config["api_key"]:
        headers["Authorization"] = f"Bearer {config['api_key']}"
    body = {
        "model": config["model"],
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
        "temperature": 0.2,
    }
    try:
        response = httpx.post(
            f"{config['base_url']}/chat/completions",
            headers=headers,
            json=body,
            timeout=60,
        )
    except httpx.HTTPError as exc:
        raise IntegrationError(503, "The language model could not be reached. No purchase quantity was calculated.") from exc
    if response.status_code >= 400:
        reason = _safe_provider_message(response.text, config["api_key"])
        detail = "The language model rejected the request. No purchase quantity was calculated."
        if reason:
            detail = f"{detail} {reason}"
        raise IntegrationError(503, detail)
    try:
        message = response.json()["choices"][0]["message"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise IntegrationError(503, "The language model returned an unusable response. No purchase quantity was calculated.") from exc
    calls = []
    for call in message.get("tool_calls") or []:
        function = call.get("function") or {}
        raw_arguments = function.get("arguments") or "{}"
        try:
            arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
        except json.JSONDecodeError:
            arguments = {}
        if not isinstance(arguments, dict):
            arguments = {}
        calls.append({"id": call.get("id") or function.get("name") or "tool", "name": function.get("name") or "", "arguments": arguments})
    return {"content": message.get("content") or "", "tool_calls": calls}
