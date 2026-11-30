"""Local desktop controls. Binds to localhost. Power actions are off by default."""

from __future__ import annotations

import os
import subprocess

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from personal_env.config import env, feature, load_env
from personal_env.pc_agent import list_processes, system_info
from personal_env.policy import is_http_url, is_safe_app_target

load_env()
app = FastAPI(title="Personal Environment Desktop API")

MEDIA = {
    "media_play": 179,
    "media_next": 176,
    "media_prev": 177,
}


class Target(BaseModel):
    target: str = ""


def _guard(header: str | None) -> None:
    expected = env("DESKTOP_TOKEN")
    if not expected or header != expected:
        raise HTTPException(status_code=401, detail="desktop token required")


def _send_key(code: int) -> None:
    script = f"(New-Object -ComObject WScript.Shell).SendKeys([char]{code})"
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        check=False,
        timeout=10,
        capture_output=True,
        text=True,
    )


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/hw")
def hardware(x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    return system_info()


@app.get("/processes")
def processes(x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    return {"processes": list_processes()}


@app.post("/app")
def open_app(body: Target, x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    if not is_safe_app_target(body.target):
        raise HTTPException(status_code=400, detail="app target rejected")
    os.startfile(body.target)  # type: ignore[attr-defined]
    return {"ok": True}


@app.post("/url")
def open_url(body: Target, x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    if not is_http_url(body.target):
        raise HTTPException(status_code=400, detail="url rejected")
    os.startfile(body.target)  # type: ignore[attr-defined]
    return {"ok": True}


@app.post("/media/{action}")
def media(action: str, x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    if action not in MEDIA:
        raise HTTPException(status_code=404, detail="unknown media action")
    _send_key(MEDIA[action])
    return {"ok": True, "action": action}


@app.post("/lock")
def lock(x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    subprocess.run(["rundll32", "user32.dll,LockWorkStation"], check=False)
    return {"ok": True}


@app.post("/power/{action}")
def power(action: str, x_personal_env_token: str | None = Header(default=None)):
    _guard(x_personal_env_token)
    if not feature("desktop_power") or env("DESKTOP_POWER_ENABLED").lower() != "true":
        raise HTTPException(status_code=403, detail="power control disabled")
    commands = {"sleep": ["rundll32", "powrprof.dll,SetSuspendState", "0,1,0"], "cancel_shutdown": ["shutdown", "/a"]}
    if action in {"shutdown", "reboot"}:
        if not feature("desktop_shutdown") or env("DESKTOP_SHUTDOWN_ENABLED").lower() != "true":
            raise HTTPException(status_code=403, detail="shutdown disabled")
        commands[action] = ["shutdown", "/s" if action == "shutdown" else "/r", "/t", "30"]
    command = commands.get(action)
    if not command:
        raise HTTPException(status_code=404, detail="unknown power action")
    subprocess.run(command, check=False)
    return {"ok": True, "action": action}


def main() -> None:
    import uvicorn

    host = env("DESKTOP_HOST", "127.0.0.1")
    port = int(env("DESKTOP_PORT", "5000") or "5000")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
