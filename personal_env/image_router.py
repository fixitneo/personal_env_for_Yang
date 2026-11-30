"""Image describe and generate through an ordered provider list."""

from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path

import httpx

from personal_env.config import CONFIG, env, expand_path, feature, model, read_json
from personal_env.image_workflows import build_workflow
from personal_env.llm import vision_payload

DESCRIBE_PROVIDERS = ("ollama", "gemini", "openrouter")
GENERATE_PROVIDERS = ("comfyui", "gemini")


def image_settings() -> dict:
    path = CONFIG / "image.json"
    if not path.exists():
        path = CONFIG / "image.example.json"
    data = read_json(path)
    if not data.get("ollama_vision_model"):
        try:
            data["ollama_vision_model"] = model("vision")
        except (FileNotFoundError, KeyError):
            data["ollama_vision_model"] = ""
    return data


def provider_order(settings: dict, key: str, allowed: tuple[str, ...]) -> list[str]:
    seen = []
    for name in settings.get(key) or []:
        item = str(name).strip().lower()
        if item in allowed and item not in seen:
            seen.append(item)
    return seen


def output_dir(settings: dict | None = None) -> Path:
    settings = settings or image_settings()
    path = expand_path(str(settings.get("output_dir") or "%USERPROFILE%\\PersonalEnv\\02_Vault\\images"))
    path.mkdir(parents=True, exist_ok=True)
    return path


async def _ollama_describe(image_bytes: bytes, prompt: str, settings: dict) -> dict:
    vision = str(settings.get("ollama_vision_model") or "").strip()
    if not vision:
        return {"success": False, "error": "비전 모델이 비어 있습니다.", "source": "ollama"}
    from personal_env.config import ollama_host

    payload = vision_payload(vision, prompt, base64.b64encode(image_bytes).decode("ascii"))
    async with httpx.AsyncClient(timeout=180) as client:
        response = await client.post(f"{ollama_host()}/api/chat", json=payload)
        body = response.json()
    if response.status_code != 200:
        return {"success": False, "error": str(body)[:400], "source": "ollama"}
    text = str(((body or {}).get("message") or {}).get("content") or "").strip()
    if not text:
        return {"success": False, "error": "빈 응답", "source": "ollama"}
    return {"success": True, "text": text, "source": "ollama", "model": vision}


async def _gemini_describe(image_bytes: bytes, prompt: str, mime: str) -> dict:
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
            {"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": encoded}}]}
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


async def _openrouter_describe(image_bytes: bytes, prompt: str, mime: str) -> dict:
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
    async with httpx.AsyncClient(timeout=40) as client:
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            json=body,
            headers={"Authorization": "Bearer " + key},
        )
        payload = response.json()
    if response.status_code != 200:
        return {"success": False, "error": str(payload)[:400], "source": "openrouter"}
    text = str((((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or "")).strip()
    if not text:
        return {"success": False, "error": "빈 응답", "source": "openrouter"}
    return {"success": True, "text": text, "source": "openrouter"}


async def describe_image(image_bytes: bytes, prompt: str, mime: str = "image/png") -> dict:
    if (CONFIG / "active.json").exists() and not feature("image"):
        return {"success": False, "error": "이미지 인식 기능이 꺼져 있습니다.", "source": "none"}
    settings = image_settings()
    errors = []
    for name in provider_order(settings, "describe_order", DESCRIBE_PROVIDERS):
        try:
            if name == "ollama":
                result = await _ollama_describe(image_bytes, prompt, settings)
            elif name == "gemini":
                result = await _gemini_describe(image_bytes, prompt, mime)
            else:
                result = await _openrouter_describe(image_bytes, prompt, mime)
        except httpx.HTTPError as exc:
            result = {"success": False, "error": str(exc), "source": name}
        if result.get("success"):
            return result
        errors.append(f"{name}: {result.get('error')}")
    return {"success": False, "error": " | ".join(errors) or "이미지 제공자가 없습니다.", "source": "none"}


async def _comfy_generate(prompt: str, settings: dict) -> dict:
    import random

    graph = build_workflow(settings, prompt, random.randint(1, 2**31 - 1))
    base = str(settings.get("comfyui_url") or "http://127.0.0.1:8188").rstrip("/")
    async with httpx.AsyncClient(timeout=30) as client:
        submitted = await client.post(f"{base}/prompt", json={"prompt": graph})
        body = submitted.json()
        if submitted.status_code != 200 or not body.get("prompt_id"):
            return {"success": False, "error": str(body)[:400], "source": "comfyui"}
        prompt_id = body["prompt_id"]
        history = {}
        for _ in range(180):
            polled = await client.get(f"{base}/history/{prompt_id}")
            history = polled.json() if polled.status_code == 200 else {}
            if prompt_id in history:
                break
            import asyncio

            await asyncio.sleep(1)
        else:
            return {"success": False, "error": "ComfyUI 응답 시간 초과", "source": "comfyui"}
        images = []
        for node in (history.get(prompt_id) or {}).get("outputs", {}).values():
            images.extend(node.get("images") or [])
        if not images:
            return {"success": False, "error": "ComfyUI 출력 이미지가 없습니다.", "source": "comfyui"}
        info = images[0]
        viewed = await client.get(
            f"{base}/view",
            params={
                "filename": info.get("filename"),
                "subfolder": info.get("subfolder") or "",
                "type": info.get("type") or "output",
            },
        )
        if viewed.status_code != 200 or not viewed.content:
            return {"success": False, "error": "ComfyUI 이미지 다운로드 실패", "source": "comfyui"}
        content = viewed.content
    return _store_png(content, "comfyui", settings)


async def _gemini_generate(prompt: str, settings: dict) -> dict:
    key = env("GEMINI_API_KEY")
    if not key:
        return {"success": False, "error": "GEMINI_API_KEY 없음", "source": "gemini"}
    model_name = str(settings.get("gemini_image_model") or "gemini-2.5-flash-image")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(url, json=body)
        payload = response.json()
    if response.status_code != 200:
        return {"success": False, "error": str(payload)[:400], "source": "gemini"}
    parts = (((payload.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
    for part in parts:
        inline = part.get("inline_data") or part.get("inlineData") or {}
        data = inline.get("data")
        if data:
            return _store_png(base64.b64decode(data), "gemini", settings)
    return {"success": False, "error": "Gemini 응답에 이미지가 없습니다.", "source": "gemini"}


def _store_png(content: bytes, source: str, settings: dict) -> dict:
    folder = output_dir(settings)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = folder / f"{stamp}-{source}.png"
    path.write_bytes(content)
    return {"success": True, "path": str(path), "source": source}


async def generate_image(prompt: str) -> dict:
    text = (prompt or "").strip()
    if not text:
        return {"success": False, "error": "프롬프트가 비어 있습니다.", "source": "none"}
    if (CONFIG / "active.json").exists() and not feature("image_generate"):
        return {"success": False, "error": "이미지 생성 기능이 꺼져 있습니다.", "source": "none"}
    settings = image_settings()
    errors = []
    for name in provider_order(settings, "generate_order", GENERATE_PROVIDERS):
        try:
            if name == "comfyui":
                result = await _comfy_generate(text, settings)
            else:
                result = await _gemini_generate(text, settings)
        except (httpx.HTTPError, ValueError) as exc:
            result = {"success": False, "error": str(exc), "source": name}
        if result.get("success"):
            return result
        errors.append(f"{name}: {result.get('error')}")
    return {"success": False, "error": " | ".join(errors) or "생성 제공자가 없습니다.", "source": "none"}
