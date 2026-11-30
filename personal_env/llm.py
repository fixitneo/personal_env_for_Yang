"""Ollama HTTP chat. No cloud call is made from this module."""

from __future__ import annotations

import json
import logging

import httpx

from personal_env.config import ollama_host

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    pass


def vision_payload(model: str, prompt: str, image_b64: str, *, temperature: float = 0.2) -> dict:
    """Ollama multimodal body. image_b64 is raw base64, without a data: prefix."""
    return {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "user", "content": prompt, "images": [image_b64]},
        ],
        "options": {"temperature": temperature},
    }


async def chat(model: str, system: str, user: str, *, temperature: float = 0.2, timeout: float = 180) -> str:
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "options": {"temperature": temperature},
    }
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(f"{ollama_host()}/api/chat", json=payload)
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPError as exc:
        raise LLMError(f"Ollama 호출 실패 ({model}): {exc}") from exc
    message = ((body or {}).get("message") or {}).get("content") or ""
    if not str(message).strip():
        raise LLMError(f"Ollama 응답이 비어 있습니다 ({model})")
    return str(message).strip()


def parse_json_object(text: str) -> dict:
    raw = text.strip()
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end < start:
        raise ValueError("JSON object not found")
    value = json.loads(raw[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("JSON value is not an object")
    return value


async def ollama_tags() -> list[str]:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{ollama_host()}/api/tags")
        response.raise_for_status()
        models = response.json().get("models") or []
    names = []
    for item in models:
        name = item.get("name") or item.get("model")
        if name:
            names.append(str(name))
    return names
