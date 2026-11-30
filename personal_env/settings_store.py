"""Load and save the editable configuration bundle."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

SECRET_KEYS = {
    "DISCORD_TOKEN",
    "DISCORD_WEBHOOK_LOGS",
    "GEMINI_API_KEY",
    "HF_API_KEY",
    "OPENROUTER_API_KEY",
    "QDRANT_API_KEY",
    "PC_AGENT_TOKEN",
    "DESKTOP_TOKEN",
    "DASHBOARD_TOKEN",
}

JSON_FILES = {
    "active": "active.json",
    "image": "image.json",
    "search": "search.json",
    "prompts": "prompts.json",
    "channels": "channels.json",
    "file_tasks": "file-tasks.json",
}

EXAMPLES = {
    "active": None,
    "image": "image.example.json",
    "search": "search.example.json",
    "prompts": "prompts.example.json",
    "channels": "channels.example.json",
    "file_tasks": "file-tasks.example.json",
}


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _env_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def read_env_map(path: Path) -> dict[str, str]:
    values = {}
    for line in _env_lines(path):
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        values[key.strip()] = value
    return values


def public_env(path: Path, example: Path | None = None) -> dict[str, dict]:
    values = read_env_map(path)
    if example is not None:
        for key, value in read_env_map(example).items():
            values.setdefault(key, value)
    output = {}
    for key, value in values.items():
        if key in SECRET_KEYS:
            output[key] = {"secret": True, "set": bool(value.strip()), "value": ""}
        else:
            output[key] = {"secret": False, "set": bool(value.strip()), "value": value}
    return output


def write_env(path: Path, updates: dict[str, str], example: Path | None = None) -> None:
    if not path.exists() and example is not None and example.exists():
        path.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    lines = _env_lines(path)
    for key, value in updates.items():
        if value is None:
            continue
        text = str(value)
        if key in SECRET_KEYS and text.strip() == "":
            continue
        prefix = key + "="
        replaced = False
        for index, line in enumerate(lines):
            if line.startswith(prefix):
                lines[index] = prefix + text
                replaced = True
                break
        if not replaced:
            lines.append(prefix + text)
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def load_bundle(root: Path) -> dict:
    config = root / "config"
    bundle = {"env": public_env(root / ".env", root / "config" / "env.example"), "files": {}}
    for key, filename in JSON_FILES.items():
        path = config / filename
        if path.exists():
            bundle["files"][key] = _read(path)
            continue
        example_name = EXAMPLES.get(key)
        if example_name and (config / example_name).exists():
            bundle["files"][key] = _read(config / example_name)
        else:
            bundle["files"][key] = {}
    return bundle


def save_bundle(root: Path, bundle: dict, *, apply: bool) -> dict:
    config = root / "config"
    files = bundle.get("files") or {}
    written = []
    for key, filename in JSON_FILES.items():
        if key not in files or not isinstance(files[key], dict):
            continue
        _write(config / filename, files[key])
        written.append(filename)
    env_updates = {}
    for key, meta in (bundle.get("env") or {}).items():
        if isinstance(meta, dict):
            env_updates[key] = str(meta.get("value") or "")
        else:
            env_updates[key] = str(meta)
    write_env(root / ".env", env_updates, root / "config" / "env.example")
    written.append(".env")
    applied = None
    if apply:
        applied = {
            "applied_at": datetime.now(timezone.utc).isoformat(),
            "profile": (files.get("active") or {}).get("profile"),
            "vision": ((files.get("active") or {}).get("models") or {}).get("vision"),
            "describe_order": (files.get("image") or {}).get("describe_order"),
            "generate_order": (files.get("image") or {}).get("generate_order"),
            "workflow": (files.get("image") or {}).get("workflow"),
        }
        data = root / "data"
        data.mkdir(parents=True, exist_ok=True)
        _write(data / "applied.json", applied)
        written.append("data/applied.json")
    return {"written": written, "applied": applied}


def profile_defaults(root: Path, profile_name: str) -> dict:
    catalog = _read(root / "config" / "hardware-profiles.json")
    spec = (catalog.get("profiles") or {}).get(profile_name)
    if not spec:
        raise KeyError(profile_name)
    bundle = load_bundle(root)
    active = dict(bundle["files"].get("active") or {})
    active["profile"] = profile_name
    active["label"] = spec.get("label")
    active["models"] = spec.get("models") or {}
    active["pull"] = spec.get("pull") or []
    active["features"] = spec.get("features") or {}
    active["whisper"] = spec.get("whisper") or {}
    active["reason"] = "대시보드에서 프로필 기본값을 불러왔습니다."
    bundle["files"]["active"] = active
    image = dict(bundle["files"].get("image") or {})
    image["ollama_vision_model"] = (spec.get("models") or {}).get("vision") or ""
    if not spec.get("features", {}).get("image_generate"):
        image["generate_order"] = []
    elif not image.get("generate_order"):
        image["generate_order"] = ["comfyui", "gemini"]
    bundle["files"]["image"] = image
    return bundle
