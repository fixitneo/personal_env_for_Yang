"""Pure checks shared by search, files, and PC actions."""

from __future__ import annotations

from urllib.parse import urlparse

DANGEROUS_MARKERS = (
    "format ",
    "format\t",
    "diskpart",
    "rm -rf",
    "rmdir /s",
    "del /f",
    "del /s",
    "shutdown",
    "restart-computer",
    "stop-computer",
    "reg delete",
    "cipher /w",
    "mkfs",
    "bcdedit",
    "remove-item -recurse",
    "remove-item -r",
    ":(){",
)

CAPABILITIES = {
    "system_info",
    "list_processes",
    "open_app",
    "open_url",
    "screenshot",
    "file_report",
    "lock",
    "media_play",
    "media_next",
    "media_prev",
}

POWER_CAPABILITIES = {"sleep", "shutdown", "reboot", "cancel_shutdown"}


def is_dangerous(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in DANGEROUS_MARKERS)


def is_safe_app_target(target: str) -> bool:
    if not target or len(target) > 240:
        return False
    if any(ch in target for ch in "&|;<>`\n\r"):
        return False
    if ".." in target or target.startswith("-"):
        return False
    return True


def is_http_url(target: str) -> bool:
    try:
        parsed = urlparse(target or "")
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def normalize_sources(raw) -> list[dict]:
    """Keep only real http(s) sources. Never invent URLs."""
    output = []
    seen = set()
    if not isinstance(raw, list):
        return output
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or item.get("link") or "").strip()
        if not is_http_url(url) or url in seen:
            continue
        seen.add(url)
        title = str(item.get("title") or url).strip() or url
        snippet = str(item.get("content") or item.get("snippet") or "").strip()
        output.append(
            {
                "citation_index": len(output) + 1,
                "title": title[:300],
                "url": url,
                "snippet": snippet[:500],
                "provider": str(item.get("provider") or item.get("engine") or "web"),
            }
        )
    return output


def sources_ok(sources: list[dict]) -> bool:
    return bool(sources)


def format_source_list(sources: list[dict]) -> str:
    lines = []
    for source in sources:
        lines.append(f"[{source['citation_index']}] {source['title']} — {source['url']}")
    return "\n".join(lines)


def choose_destination(filename: str, rules: list[dict]) -> str | None:
    suffix = ""
    if "." in filename:
        suffix = "." + filename.lower().rsplit(".", 1)[-1]
    for rule in rules:
        extensions = [str(item).lower() for item in rule.get("extensions") or []]
        if suffix and suffix in extensions:
            dest = str(rule.get("dest") or "").strip()
            return dest or None
    return None


def destination_allowed(dest: str, allowed: set[str]) -> bool:
    cleaned = (dest or "").replace("\\", "/").strip().strip("/")
    return bool(cleaned) and cleaned in allowed and ".." not in cleaned.split("/")
