"""One OpenAI-compatible chat call. No provider SDK is required."""

from __future__ import annotations

import json
import time

import httpx

from app.ai.errors import IntegrationError
from app.core.configuration import settings

NOT_CONFIGURED = (
    "The StockWise assistant is not configured. Set ASSISTANT_PROVIDER, ASSISTANT_MODEL, "
    "and ASSISTANT_API_KEY in the API environment. Ollama does not need a key. "
    "No quantity was calculated."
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


def _post(payload: dict) -> httpx.Response:
    config = provider_config()
    headers = {"Content-Type": "application/json"}
    if config["api_key"]:
        headers["Authorization"] = f"Bearer {config['api_key']}"
    attempts = 1 + max(0, int(settings.assistant_max_retries))
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            response = httpx.post(
                f"{config['base_url']}/chat/completions",
                headers=headers,
                json=payload,
                timeout=float(settings.assistant_request_timeout_seconds),
            )
        except httpx.HTTPError as exc:
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise IntegrationError(
                503, "The language model could not be reached. No quantity was calculated."
            ) from exc
        if response.status_code in {429, 500, 502, 503, 504} and attempt + 1 < attempts:
            time.sleep(0.5 * (attempt + 1))
            continue
        return response
    raise IntegrationError(503, "The language model could not be reached.") from last_error


def complete(messages: list[dict], tools: list[dict]) -> dict:
    """Return the assistant text or the tool calls from one response."""
    config = provider_config()
    body = {
        "model": config["model"],
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
        "temperature": float(settings.assistant_temperature),
        "max_tokens": int(settings.assistant_max_output_tokens),
    }
    response = _post(body)
    if response.status_code >= 400:
        reason = _safe_provider_message(response.text, config["api_key"])
        detail = "The language model rejected the request. No quantity was calculated."
        if response.status_code == 429:
            detail = "The language model is rate limited. Please retry shortly. No quantity was calculated."
        if reason:
            detail = f"{detail} {reason}"
        raise IntegrationError(503, detail)
    try:
        message = response.json()["choices"][0]["message"]
    except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
        raise IntegrationError(503, "The language model returned an unusable response. No quantity was calculated.") from exc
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
