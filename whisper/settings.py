"""Resolve the faster-whisper model for the selected hardware profile."""

from __future__ import annotations

import os
from pathlib import Path


def whisper_root(default: Path | None = None) -> Path:
    override = os.environ.get("WHISPER_ROOT", "").strip()
    if override:
        return Path(os.path.expandvars(override))
    system_root = Path(r"C:\Whisper")
    if system_root.exists():
        return system_root
    if default is not None:
        return default
    home = os.environ.get("USERPROFILE") or str(Path.home())
    return Path(home) / "Whisper"


def resolve_whisper(block: dict, *, nvidia: bool) -> dict:
    """Apply env overrides. `auto` uses CUDA only when an NVIDIA GPU is present."""
    resolved = {
        "model": str(block.get("model") or "large-v3"),
        "device": str(block.get("device") or "auto"),
        "compute_type": str(block.get("compute_type") or "float16"),
        "language": str(block.get("language") or "en"),
        "beam_size": int(block.get("beam_size") or 5),
        "vad_filter": bool(block.get("vad_filter", True)),
    }
    for key, env_name in (
        ("model", "WHISPER_MODEL"),
        ("device", "WHISPER_DEVICE"),
        ("compute_type", "WHISPER_COMPUTE_TYPE"),
        ("language", "WHISPER_LANGUAGE"),
    ):
        value = os.environ.get(env_name, "").strip()
        if value:
            resolved[key] = value
    device = resolved["device"].lower()
    if device == "auto":
        if nvidia:
            resolved["device"] = "cuda"
            if resolved["compute_type"] == "float16" and resolved["model"] in {"small", "base", "tiny"}:
                resolved["compute_type"] = "int8"
        else:
            resolved["device"] = "cpu"
            resolved["compute_type"] = "int8"
    elif device == "cuda" and not nvidia:
        resolved["device"] = "cpu"
        resolved["compute_type"] = "int8"
    else:
        resolved["device"] = device
    if resolved["language"].lower() in {"auto", "detect", "none"}:
        resolved["language"] = ""
    return resolved
