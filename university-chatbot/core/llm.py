"""LLM transport for Campus AI.

Supports both Ollama targets with the same code path:

* Local Ollama  -> http://localhost:11434 (no key, no credits)
* Ollama Cloud  -> https://ollama.com (needs OLLAMA_API_KEY and account credits)

The backend is chosen from `.streamlit/secrets.toml`:
    OLLAMA_HOST   "http://localhost:11434"  or  "https://ollama.com"
    OLLAMA_MODEL  "qwen3:1.7b"
    OLLAMA_API_KEY  (cloud only)

If OLLAMA_HOST is unset, a reachable local daemon wins over the cloud.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Iterator

import requests
import streamlit as st

LOCAL_HOST = "http://localhost:11434"
CLOUD_HOST = "https://ollama.com"
DEFAULT_MODEL = "qwen3:1.7b"
TIMEOUT = (5, 180)


class LLMError(RuntimeError):
    """Human-readable failure with an actionable hint."""

    def __init__(self, message: str, hint: str = ""):
        super().__init__(message)
        self.message = message
        self.hint = hint


@dataclass
class Backend:
    host: str
    model: str
    api_key: str = ""
    is_cloud: bool = False
    available: bool = True
    detail: str = ""
    models: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return "Ollama Cloud" if self.is_cloud else "Local Ollama"


def _secret(key: str, default: str = "") -> str:
    env = os.getenv(key)
    if env is not None and env.strip():
        return env.strip()
    try:
        value = st.secrets.get(key, default)
        return str(value).strip() if value is not None else default
    except Exception:
        return default


def _headers(api_key: str) -> dict:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _list_models(host: str, api_key: str) -> list[str]:
    try:
        r = requests.get(f"{host}/api/tags", headers=_headers(api_key), timeout=4)
        if r.status_code != 200:
            return []
        return [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
    except Exception:
        return []


def _db_settings() -> dict:
    """Ollama host/model saved from the admin Settings page.

    The portal is the primary configuration surface, so these values take
    precedence over secrets. Secrets only supply the initial defaults.
    """
    try:
        from database import get_model_config

        config = get_model_config() or {}
        return {
            "host": str(config.get("ollama_host") or "").strip(),
            "model": str(config.get("ollama_model") or "").strip(),
        }
    except Exception:
        return {}


def resolve_backend() -> Backend:
    """Pick a working backend. Admin settings win over secrets/env."""
    settings = _db_settings()
    configured_host = settings.get("host") or _secret("OLLAMA_HOST")
    api_key = _secret("OLLAMA_API_KEY")
    model = settings.get("model") or _secret("OLLAMA_MODEL") or DEFAULT_MODEL

    # Explicit cloud
    if configured_host.startswith("http") and "ollama.com" in configured_host:
        models = _list_models(configured_host, api_key)
        return Backend(
            host=configured_host.rstrip("/"),
            model=model,
            api_key=api_key,
            is_cloud=True,
            available=bool(models),
            detail="Account reachable" if models else "No API key or account unreachable",
            models=models,
        )

    # Explicit local, or auto-detect
    local_host = configured_host.rstrip("/") if configured_host else LOCAL_HOST
    models = _list_models(local_host, "")
    if models:
        if model not in models:
            if f"{model}:latest" in models:
                model = f"{model}:latest"
            else:
                preferred = next((m for m in models if m.startswith("qwen3")), models[0])
                model = preferred
        return Backend(
            host=local_host,
            model=model,
            is_cloud=False,
            available=True,
            detail=f"{len(models)} model(s) ready",
            models=models,
        )

    # Fall back to cloud
    cloud_models = _list_models(CLOUD_HOST, api_key)
    cloud_ready = bool(cloud_models and api_key)
    return Backend(
        host=CLOUD_HOST,
        model=model,
        api_key=api_key,
        is_cloud=True,
        available=cloud_ready,
        detail="Cloud fallback active" if cloud_ready else "Local daemon offline",
        models=cloud_models,
    )


def _raise_for(response: requests.Response, backend: Backend) -> None:
    if response.status_code == 200:
        return
    try:
        message = response.json().get("error", "")
    except Exception:
        message = response.text[:300]

    lowered = message.lower()
    if response.status_code == 402 or "usage credits" in lowered:
        raise LLMError(
            "Ollama Cloud has no usage credits left.",
            "Add credits at https://ollama.com/plans, or point OLLAMA_HOST at a "
            "local Ollama daemon (http://localhost:11434) which needs no credits.",
        )
    if response.status_code == 404 or "not found" in lowered:
        options = ", ".join(backend.models[:6]) or "none reported"
        raise LLMError(
            f"Model '{backend.model}' is not available on {backend.label}.",
            f"Available models: {options}. Change it under Admin > Settings.",
        )
    if response.status_code in (401, 403):
        raise LLMError(
            "Ollama rejected the API key.",
            "Check OLLAMA_API_KEY in .streamlit/secrets.toml.",
        )
    raise LLMError(f"{backend.label} returned {response.status_code}: {message[:200]}")


def _payload(
    backend: Backend,
    messages: list[dict],
    stream: bool,
    temperature: float,
    max_tokens: int | None = None,
) -> dict:
    options = {"temperature": temperature}
    if max_tokens:
        options["num_predict"] = int(max_tokens)
    return {
        "model": backend.model,
        "messages": messages,
        "stream": stream,
        "think": False,
        "options": options,
    }


def _clean(text: str) -> str:
    """Drop qwen3-style reasoning blocks if the model emits them anyway."""
    while "<think>" in text and "</think>" in text:
        start = text.index("<think>")
        end_idx = text.find("</think>", start)
        if end_idx == -1:
            break
        end = end_idx + len("</think>")
        text = text[:start] + text[end:]
    if "</think>" in text:
        text = text.split("</think>", 1)[1]
    return text


def chat_stream(
    messages: list[dict],
    temperature: float = 0.4,
    backend: Backend | None = None,
    max_tokens: int | None = None,
) -> Iterator[str]:
    """Yield response text chunks. Raises LLMError with a usable hint."""
    backend = backend or resolve_backend()
    try:
        response = requests.post(
            f"{backend.host}/api/chat",
            headers=_headers(backend.api_key),
            data=json.dumps(_payload(backend, messages, True, temperature, max_tokens)),
            stream=True,
            timeout=TIMEOUT,
        )
    except requests.exceptions.ConnectionError as exc:
        raise LLMError(
            f"Could not reach Ollama at {backend.host}.",
            "Start it with `ollama serve`, or set OLLAMA_HOST to a reachable host.",
        ) from exc

    if response.status_code != 200:
        _raise_for(response, backend)
        return

    buffer = ""
    started = False
    for raw in response.iter_lines(decode_unicode=True):
        if not raw:
            continue
        try:
            chunk = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if chunk.get("error"):
            raise LLMError(str(chunk["error"]))

        piece = (chunk.get("message") or {}).get("content", "")
        if piece:
            if started:
                yield piece
            else:
                buffer += piece
                stripped = buffer.lstrip()
                if stripped.startswith("<think>"):
                    if "</think>" in buffer:
                        tail = buffer.split("</think>", 1)[1]
                        started = True
                        if tail:
                            yield tail
                elif (
                    "</think>" in buffer
                    or len(buffer) >= 32
                    or (len(stripped) >= 7 and not "<think>".startswith(stripped))
                    or (stripped and not "<think>".startswith(stripped))
                ):
                    started = True
                    yield _clean(buffer) if "</think>" in buffer else buffer
                # else: keep buffering until we can tell whether a think block starts

        if chunk.get("done"):
            break

    if not started and buffer:
        yield _clean(buffer)


def chat_once(
    messages: list[dict],
    temperature: float = 0.4,
    backend: Backend | None = None,
    max_tokens: int | None = None,
) -> str:
    """Non-streaming completion, used for tests and fallbacks."""
    backend = backend or resolve_backend()
    try:
        response = requests.post(
            f"{backend.host}/api/chat",
            headers=_headers(backend.api_key),
            data=json.dumps(_payload(backend, messages, False, temperature, max_tokens)),
            timeout=TIMEOUT,
        )
    except requests.exceptions.ConnectionError as exc:
        raise LLMError(
            f"Could not reach Ollama at {backend.host}.",
            "Start it with `ollama serve`, or set OLLAMA_HOST to a reachable host.",
        ) from exc

    _raise_for(response, backend)
    body = response.json()
    return _clean((body.get("message") or {}).get("content", "")).strip()


def build_messages(system_prompt: str, history: list[dict], question: str) -> list[dict]:
    """Compose the chat payload with a bounded history window."""
    messages = [{"role": "system", "content": system_prompt}]
    for item in history[-8:]:
        role = item.get("role")
        if role in ("user", "assistant") and item.get("content"):
            messages.append({"role": role, "content": item["content"]})
    messages.append({"role": "user", "content": question})
    return messages
