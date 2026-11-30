"""Paths, environment, and generated config files."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
DATA = ROOT / "data"
DOCS = ROOT / "docs"


def ensure_runtime_dirs() -> None:
    DATA.mkdir(exist_ok=True)
    (DATA / "reports").mkdir(exist_ok=True)
    (DATA / "approvals").mkdir(exist_ok=True)
    (ROOT / "logs").mkdir(exist_ok=True)


def load_env() -> None:
    env_path = ROOT / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def copy_if_missing(example: Path, target: Path) -> bool:
    if target.exists():
        return False
    target.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
    return True


def expand_path(value: str) -> Path:
    raw = os.path.expandvars(value or "")
    return Path(os.path.expanduser(raw))


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def active_config() -> dict:
    path = CONFIG / "active.json"
    if not path.exists():
        raise FileNotFoundError("config/active.json 이 없습니다. installer/setup.ps1 을 먼저 실행하세요.")
    return read_json(path)


def model(role: str) -> str:
    models = active_config().get("models") or {}
    value = models.get(role) or models.get("chat")
    if not value:
        raise KeyError(f"model role missing: {role}")
    return str(value)


def feature(name: str) -> bool:
    return bool((active_config().get("features") or {}).get(name))


def prompts() -> dict:
    path = CONFIG / "prompts.json"
    if not path.exists():
        path = CONFIG / "prompts.example.json"
    return read_json(path)


def channels() -> dict:
    path = CONFIG / "channels.json"
    if not path.exists():
        path = CONFIG / "channels.example.json"
    data = read_json(path)
    return {key: str(value).strip() for key, value in data.items()}


def search_config() -> dict:
    path = CONFIG / "search.json"
    if not path.exists():
        path = CONFIG / "search.example.json"
    return read_json(path)


def file_config() -> dict:
    path = CONFIG / "file-tasks.json"
    if not path.exists():
        path = CONFIG / "file-tasks.example.json"
    return read_json(path)


def file_root() -> Path:
    override = env("PERSONAL_ENV_ROOT")
    if override:
        return expand_path(override)
    return expand_path(str(file_config().get("root") or "%USERPROFILE%\\PersonalEnv"))


def ollama_host() -> str:
    return env("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")


def allowed_user_ids() -> set[int]:
    raw = env("DISCORD_ALLOWED_USER_IDS")
    values = set()
    for part in raw.replace(";", ",").split(","):
        part = part.strip()
        if part.isdigit():
            values.add(int(part))
    return values


def _put_env_line(text: str, key: str, value: str) -> str:
    lines = text.splitlines()
    prefix = key + "="
    replaced = False
    for index, line in enumerate(lines):
        if line.startswith(prefix):
            lines[index] = prefix + value
            replaced = True
            break
    if not replaced:
        lines.append(prefix + value)
    return "\n".join(lines) + "\n"


def ensure_env_file() -> list[str]:
    target = ROOT / ".env"
    example = CONFIG / "env.example"
    created = False
    if not target.exists():
        target.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        created = True
    text = target.read_text(encoding="utf-8")
    notes = []
    if created:
        notes.append(".env 파일을 만들었습니다. Discord 토큰과 허용 사용자 ID를 넣으세요.")
    for key in ("PC_AGENT_TOKEN", "DESKTOP_TOKEN"):
        current = ""
        for line in text.splitlines():
            if line.startswith(key + "="):
                current = line.split("=", 1)[1].strip()
        if not current:
            text = _put_env_line(text, key, secrets.token_urlsafe(24))
            notes.append(f"{key} 값을 생성해 .env 에 기록했습니다.")
    target.write_text(text, encoding="utf-8")
    return notes


def write_active(profile_name: str, spec: dict, hardware: dict, reason: str) -> Path:
    payload = {
        "profile": profile_name,
        "label": spec.get("label"),
        "reason": reason,
        "hardware": hardware,
        "models": spec.get("models") or {},
        "pull": spec.get("pull") or [],
        "features": spec.get("features") or {},
        "whisper": spec.get("whisper") or {},
        "ollama_host": "http://127.0.0.1:11434",
    }
    path = CONFIG / "active.json"
    write_json(path, payload)
    write_json(DATA / "selection.json", payload)
    return path
