"""Operator commands: explain, configure, status, services, files, search."""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys

from personal_env.briefing import opening
from personal_env.config import (
    CONFIG,
    ROOT,
    active_config,
    copy_if_missing,
    ensure_env_file,
    ensure_runtime_dirs,
    load_env,
    ollama_host,
    write_active,
)
from personal_env.hardware import describe, detect_hardware, load_profiles, select_profile
from personal_env.llm import ollama_tags


def command_explain() -> int:
    print(opening())
    return 0


def command_configure(profile: str) -> int:
    ensure_runtime_dirs()
    notes = ensure_env_file()
    load_env()
    copy_if_missing(CONFIG / "channels.example.json", CONFIG / "channels.json")
    copy_if_missing(CONFIG / "prompts.example.json", CONFIG / "prompts.json")
    copy_if_missing(CONFIG / "search.example.json", CONFIG / "search.json")
    copy_if_missing(CONFIG / "image.example.json", CONFIG / "image.json")
    copy_if_missing(CONFIG / "file-tasks.example.json", CONFIG / "file-tasks.json")
    hardware = detect_hardware()
    catalog = load_profiles(CONFIG / "hardware-profiles.json")
    name, reason = select_profile(catalog, hardware, profile)
    spec = catalog["profiles"][name]
    write_active(name, spec, hardware.as_dict(), reason)
    print(describe(hardware, name, spec, reason))
    for note in notes:
        print(note)
    print("구성 파일: config/active.json")
    print("다음으로 모델 다운로드, 검색, OpenClaw, Whisper, Discord 토큰을 설치 스크립트가 처리합니다.")
    return 0


async def command_status_async() -> int:
    load_env()
    ensure_runtime_dirs()
    try:
        active = active_config()
    except FileNotFoundError as exc:
        print(exc)
        return 1
    print(json.dumps({"profile": active.get("profile"), "models": active.get("models"), "whisper": active.get("whisper"), "features": active.get("features")}, ensure_ascii=False, indent=2))
    try:
        names = await ollama_tags()
        print("ollama:", ", ".join(names) or "(none)")
    except Exception as exc:
        print(f"ollama unreachable at {ollama_host()}: {exc}")
    return 0


def command_search(query: str, mode: str) -> int:
    load_env()
    from personal_env.search_facade import search

    result = asyncio.run(search(query, mode=mode))
    print(result.render())
    return 0 if result.ok else 1


def command_file(action: str, apply: bool) -> int:
    load_env()
    from personal_env.file_tasks import build_catalog, init_tree, render_sort_report, sort_inbox

    if action == "init":
        print(init_tree())
        return 0
    if action == "catalog":
        report = build_catalog()
        print(f"documents {report['count']} -> {report['report_path']}")
        return 0
    report = asyncio.run(sort_inbox(apply=apply))
    print(render_sort_report(report))
    return 0


def command_service(name: str) -> int:
    load_env()
    if name == "discord":
        from personal_env.discord_bot import main as run_discord

        run_discord()
        return 0
    if name == "pc":
        from personal_env.pc_agent import main as run_pc

        run_pc()
        return 0
    if name == "desktop":
        from personal_env.desktop_api import main as run_desktop

        run_desktop()
        return 0
    if name == "whisper":
        script = ROOT / "whisper" / "transcribe.py"
        return subprocess.call([sys.executable, str(script)])
    if name == "dashboard":
        from personal_env.dashboard import main as run_dashboard

        run_dashboard()
        return 0
    if name == "discord-init":
        from personal_env.discord_setup import ensure_channels

        print(json.dumps(asyncio.run(ensure_channels()), ensure_ascii=False, indent=2))
        return 0
    print("unknown service")
    return 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="personal_env")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("explain")
    configure = sub.add_parser("configure")
    configure.add_argument("--profile", default="auto")
    sub.add_parser("status")
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--mode", default="balanced")
    files = sub.add_parser("file")
    files.add_argument("action", choices=["init", "sort", "catalog"])
    files.add_argument("--apply", action="store_true")
    service = sub.add_parser("service")
    service.add_argument("name", choices=["discord", "pc", "desktop", "whisper", "discord-init", "dashboard"])
    args = parser.parse_args(argv)
    if args.command == "explain":
        return command_explain()
    if args.command == "configure":
        return command_configure(args.profile)
    if args.command == "status":
        return asyncio.run(command_status_async())
    if args.command == "search":
        return command_search(args.query, args.mode)
    if args.command == "file":
        return command_file(args.action, args.apply)
    if args.command == "service":
        return command_service(args.name)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
