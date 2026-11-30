"""Local settings dashboard. Bind address defaults to 127.0.0.1."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from personal_env.config import ROOT, env, load_env
from personal_env.hardware import detect_hardware
from personal_env.settings_store import load_bundle, profile_defaults, save_bundle

PAGE = Path(__file__).resolve().parent / "dashboard.html"
LOCAL_HOSTS = {"127.0.0.1", "::1", "testclient"}

app = FastAPI(title="Personal Environment Dashboard")


@app.middleware("http")
async def guard(request: Request, call_next):
    load_env()
    host = request.client.host if request.client else ""
    if host not in LOCAL_HOSTS:
        return JSONResponse({"detail": "localhost only"}, status_code=403)
    token = env("DASHBOARD_TOKEN")
    if token and request.url.path.startswith("/api/"):
        header = request.headers.get("x-dashboard-token", "")
        if header != token:
            return JSONResponse({"detail": "dashboard token required"}, status_code=401)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
def page():
    return HTMLResponse(PAGE.read_text(encoding="utf-8"))


@app.get("/api/settings")
def get_settings():
    return load_bundle(ROOT)


@app.post("/api/settings")
async def post_settings(request: Request):
    payload = await request.json()
    apply = str(request.query_params.get("apply") or "") in {"1", "true"}
    return save_bundle(ROOT, payload, apply=apply)


@app.post("/api/profile-defaults")
async def post_profile(request: Request):
    payload = await request.json()
    name = str(payload.get("profile") or "")
    try:
        return profile_defaults(ROOT, name)
    except KeyError:
        return JSONResponse({"detail": "unknown profile"}, status_code=404)


@app.get("/api/hardware")
def hardware():
    info = detect_hardware()
    return info.as_dict()


def main() -> None:
    import uvicorn

    load_env()
    host = env("DASHBOARD_HOST", "127.0.0.1") or "127.0.0.1"
    port = int(env("DASHBOARD_PORT", "8787") or "8787")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
