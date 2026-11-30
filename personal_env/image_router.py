"""Optional vision providers. Local vision is used only when a model name is configured."""

from __future__ import annotations

import base64

import httpx

from personal_env.config import env, model
from personal_env.llm import LLMError, chat


async def _gemini(image_bytes: bytes, prompt: str, mime: str) -> dict:
    key = env("GEMINI_API_KEY")
    if not key:
        return {"success": False, "error": "GEMINI_API_KEY 없음", "source": "gemini"}
    encoded = base64.b64encode(image_bytes).decode("ascii")
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.0-flash:generateContent?key=" + key
    )
    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime, "data": encoded}},
                ]
            }
        ]
    }
    async with httpx.AsyncClient(timeout=40) as client:
        response = await client.post(url, json=body)
        payload = response.json()
    if response.status_code != 200:
        return {"success": False, "error": str(payload)[:400], "source": "gemini"}
    parts = (((payload.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
    text = "\n".join(str(part.get("text") or "") for part in parts).strip()
    if not text:
        return {"success": False, "error": "빈 응답", "source": "gemini"}
    return {"success": True, "text": text, "source": "gemini"}


async def _openrouter(image_bytes: bytes, prompt: str, mime: str) -> dict:
    key = env("OPENROUTER_API_KEY")
    if not key:
        return {"success": False, "error": "OPENROUTER_API_KEY 없음", "source": "openrouter"}
    encoded = base64.b64encode(image_bytes).decode("ascii")
    vision_model = env("OPENROUTER_VISION_MODEL", "google/gemma-3-27b-it")
    body = {
        "model": vision_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}"}},
                ],
            }
        ],
    }
    headers = {"Authorization": "Bearer " + key}
    async with httpx.AsyncClient(timeout=40) as client:
        response = await client.post("https://openrouter.ai/api/v1/chat/completions", json=body, headers=headers)
        payload = response.json()
    if response.status_code != 200:
        return {"success": False, "error": str(payload)[:400], "source": "openrouter"}
    text = (((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    if not text:
        return {"success": False, "error": "빈 응답", "source": "openrouter"}
    return {"success": True, "text": text, "source": "openrouter"}


async def describe_image(image_bytes: bytes, prompt: str, mime: str = "image/png") -> dict:
    for parser in (_gemini, _openrouter):
        try:
            result = await parser(image_bytes, prompt, mime)
        except httpx.HTTPError as exc:
            result = {"success": False, "error": str(exc), "source": parser.__name__}
        if result.get("success"):
            return result
    vision = ""
    try:
        vision = model("vision")
    except KeyError:
        vision = ""
    if vision:
        try:
            text = await chat(vision, "이미지를 직접 받지 못한 상태입니다.", prompt)
            return {"success": True, "text": text, "source": "ollama-text-fallback"}
        except LLMError as exc:
            return {"success": False, "error": str(exc), "source": "ollama"}
    return {
        "success": False,
        "error": "이미지 해석 키가 없고 로컬 비전 모델도 지정되지 않았습니다.",
        "source": "none",
    }
