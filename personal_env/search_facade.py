"""Perplexity-style search: retrieve sources, then answer with citations.

Order:
1. Vane at VANE_BASE_URL when healthy and the result includes sources.
2. SearXNG JSON, then a local model. The source list is appended by this module.
Empty sources are a failed search, not an answer.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import httpx

from personal_env.config import env, feature, model, prompts, search_config
from personal_env.llm import LLMError, chat
from personal_env.policy import format_source_list, normalize_sources, sources_ok

logger = logging.getLogger(__name__)


@dataclass
class SearchAnswer:
    ok: bool
    answer: str
    sources: list[dict] = field(default_factory=list)
    path_used: str = "none"
    error: str = ""

    def render(self) -> str:
        if not self.ok:
            return self.error or "검색 근거가 없습니다."
        listing = format_source_list(self.sources)
        body = self.answer.strip()
        if listing and listing not in body:
            body = body + "\n\n출처\n" + listing
        return body


def _mode(name: str | None) -> tuple[str, dict]:
    config = search_config()
    selected = name or config.get("default_mode") or "balanced"
    modes = config.get("modes") or {}
    if selected not in modes:
        selected = "balanced" if "balanced" in modes else next(iter(modes), "balanced")
    return selected, modes.get(selected) or {"results": 5, "model_role": "search"}


async def _vane(query: str, mode_name: str, mode_spec: dict) -> SearchAnswer | None:
    if not feature("vane"):
        return None
    base = env("VANE_BASE_URL", "http://127.0.0.1:3000").rstrip("/")
    role = str(mode_spec.get("model_role") or "search")
    body = {
        "optimizationMode": mode_name if mode_name in {"speed", "balanced", "quality"} else "balanced",
        "sources": ["web"],
        "query": query,
        "history": [],
        "stream": False,
        "chatModel": {"key": model(role)},
        "embeddingModel": {"key": model("embed")},
    }
    try:
        async with httpx.AsyncClient(timeout=180) as client:
            health = await client.get(f"{base}/api/providers")
            if health.status_code != 200:
                return None
            providers = (health.json() or {}).get("providers") or []
            provider_id = ""
            for provider in providers:
                name = str(provider.get("name") or "").lower()
                keys = [str(item.get("key") or "") for item in provider.get("chatModels") or []]
                if "ollama" in name or any(token in ",".join(keys) for token in ("llama", "qwen", "phi")):
                    provider_id = str(provider.get("id") or "")
                    break
            if provider_id:
                body["chatModel"]["providerId"] = provider_id
                body["embeddingModel"]["providerId"] = provider_id
            response = await client.post(f"{base}/api/search", json=body)
            if response.status_code != 200:
                return None
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("Vane unavailable: %s", exc)
        return None
    sources = normalize_sources((payload or {}).get("sources") or [])
    message = str((payload or {}).get("message") or "").strip()
    if not sources_ok(sources) or not message:
        return None
    for source in sources:
        source["provider"] = source.get("provider") or "vane"
    return SearchAnswer(True, message, sources, "vane")


async def _searx(query: str, limit: int) -> list[dict]:
    if not feature("searxng"):
        return []
    base = env("SEARXNG_URL", "http://127.0.0.1:8888").rstrip("/")
    language = str(search_config().get("language") or "ko-KR")
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(
                f"{base}/search",
                params={"q": query, "format": "json", "language": language},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.info("SearXNG unavailable: %s", exc)
        return []
    raw = []
    for item in (payload or {}).get("results") or []:
        raw.append(
            {
                "title": item.get("title"),
                "url": item.get("url"),
                "content": item.get("content"),
                "provider": item.get("engine") or "searxng",
            }
        )
    return normalize_sources(raw)[:limit]


async def search(query: str, *, mode: str | None = None) -> SearchAnswer:
    text = (query or "").strip()
    if not text:
        return SearchAnswer(False, "", error="검색어가 비어 있습니다.")
    mode_name, mode_spec = _mode(mode)
    vane_answer = await _vane(text, mode_name, mode_spec)
    if vane_answer and vane_answer.ok:
        return vane_answer
    limit = int(mode_spec.get("results") or 5)
    sources = await _searx(text, limit)
    if not sources_ok(sources):
        return SearchAnswer(
            False,
            "",
            path_used="none",
            error="검색 근거 없음. Vane과 SearXNG에서 사용할 출처를 받지 못했습니다.",
        )
    evidence = []
    for source in sources:
        evidence.append(
            f"[{source['citation_index']}] {source['title']}\nURL: {source['url']}\n내용: {source['snippet']}"
        )
    system = prompts().get("search") or "출처에만 근거해 답하세요."
    role = str(mode_spec.get("model_role") or "search")
    try:
        answer = await chat(
            model(role),
            system,
            "질문: " + text + "\n\n출처:\n" + "\n\n".join(evidence),
            temperature=0.1,
        )
    except LLMError as exc:
        listing = format_source_list(sources)
        return SearchAnswer(
            True,
            "검색 출처는 확보했지만 답변 모델 호출에 실패했습니다.\n" + str(exc) + "\n\n출처\n" + listing,
            sources,
            "searxng",
        )
    return SearchAnswer(True, answer, sources, "searxng")
