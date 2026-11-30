"""Local PC capabilities. Raw shell stays off unless PC_EXEC_ENABLED=true."""

from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path

import psutil
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from personal_env.config import env, feature, file_root, load_env
from personal_env.policy import CAPABILITIES, is_dangerous, is_http_url, is_safe_app_target

load_env()
app = FastAPI(title="Personal Environment PC Agent")


class Command(BaseModel):
    command: str
    context: str = ""


class CapabilityRequest(BaseModel):
    capability: str
    target: str = ""


def _token_ok(header: str | None) -> bool:
    expected = env("PC_AGENT_TOKEN")
    return bool(expected) and header == expected


def _guard(header: str | None) -> None:
    if not _token_ok(header):
        raise HTTPException(status_code=401, detail="PC agent token required")


def system_info() -> dict:
    memory = psutil.virtual_memory()
    disk_path = "C:\\" if Path("C:\\").exists() else "/"
    disk = psutil.disk_usage(disk_path)
    gpu = ""
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        gpu = (result.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired):
        gpu = ""
    return {
        "os": platform.platform(),
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "ram_total_gb": round(memory.total / 1024**3, 1),
        "ram_used_gb": round(memory.used / 1024**3, 1),
        "disk_free_gb": round(disk.free / 1024**3, 1),
        "gpu": gpu,
    }


def list_processes(limit: int = 15) -> list[dict]:
    rows = []
    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = proc.info
            rss = info["memory_info"].rss if info.get("memory_info") else 0
            rows.append({"pid": info["pid"], "name": info["name"], "ram_mb": round(rss / 1024**2, 1)})
        except (psutil.Error, KeyError):
            continue
    rows.sort(key=lambda item: item["ram_mb"], reverse=True)
    return rows[:limit]


def run_capability(capability: str, target: str = "") -> dict:
    name = (capability or "").strip()
    if name not in CAPABILITIES:
        return {"ok": False, "output": "허용되지 않은 기능입니다."}
    if name == "system_info":
        return {"ok": True, "output": system_info()}
    if name == "list_processes":
        return {"ok": True, "output": list_processes()}
    if name == "file_report":
        return {"ok": True, "output": f"파일 루트: {file_root()}"}
    if name == "open_url":
        if not is_http_url(target):
            return {"ok": False, "output": "http 또는 https URL만 열 수 있습니다."}
        os.startfile(target)  # type: ignore[attr-defined]
        return {"ok": True, "output": "URL을 열었습니다."}
    if name == "open_app":
        if not is_safe_app_target(target):
            return {"ok": False, "output": "앱 이름 또는 경로가 허용되지 않습니다."}
        os.startfile(target)  # type: ignore[attr-defined]
        return {"ok": True, "output": "실행을 요청했습니다."}
    if name == "screenshot":
        try:
            from PIL import ImageGrab
        except ImportError:
            return {"ok": False, "output": "Pillow가 설치되지 않았습니다."}
        path = file_root() / "reports" / "screenshot.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        ImageGrab.grab().save(path)
        return {"ok": True, "output": str(path)}
    if name in {"lock", "media_play", "media_next", "media_prev"}:
        return {"ok": False, "output": "이 기능은 desktop API에서 처리합니다."}
    return {"ok": False, "output": "처리되지 않은 기능입니다."}


@app.get("/health")
def health():
    return {"ok": True, "exec_enabled": feature("pc_exec") and env("PC_EXEC_ENABLED").lower() == "true"}


@app.get("/system")
def system(x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    return system_info()


@app.get("/processes")
def processes(x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    return {"processes": list_processes()}


@app.post("/capability")
def capability(body: CapabilityRequest, x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    try:
        return run_capability(body.capability, body.target)
    except OSError as exc:
        return {"ok": False, "output": str(exc)}


@app.post("/execute")
def execute(body: Command, x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    enabled = feature("pc_exec") and env("PC_EXEC_ENABLED").lower() == "true"
    if not enabled:
        raise HTTPException(status_code=403, detail="raw shell is disabled")
    if is_dangerous(body.command):
        return {"output": "위험 명령을 차단했습니다."}
    try:
        result = subprocess.run(
            body.command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            encoding="utf-8",
            errors="ignore",
        )
    except subprocess.TimeoutExpired:
        return {"output": "제한 시간 30초를 초과했습니다."}
    except OSError as exc:
        return {"output": str(exc)}
    return {"output": result.stdout or result.stderr or "실행 완료"}


def main() -> None:
    import uvicorn

    host = env("PC_AGENT_HOST", "127.0.0.1")
    port = int(env("PC_AGENT_PORT", "8765") or "8765")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
