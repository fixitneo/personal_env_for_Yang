"""Inbox sort and document catalog. The model may only pick an allowed folder."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from personal_env.config import DATA, ensure_runtime_dirs, feature, file_config, file_root, model, prompts
from personal_env.llm import LLMError, chat, parse_json_object
from personal_env.policy import choose_destination, destination_allowed


def allowed_folders(config: dict | None = None) -> set[str]:
    config = config or file_config()
    return {str(item).replace("\\", "/").strip("/") for item in config.get("folders") or []}


def init_tree(root: Path | None = None) -> Path:
    config = file_config()
    root = root or file_root()
    for folder in allowed_folders(config):
        (root / folder).mkdir(parents=True, exist_ok=True)
    (root / "reports").mkdir(parents=True, exist_ok=True)
    return root


def plan_name(filename: str, config: dict | None = None) -> str | None:
    config = config or file_config()
    dest = choose_destination(filename, config.get("rules") or [])
    if dest and destination_allowed(dest, allowed_folders(config)):
        return dest
    return None


async def classify_unknown(filename: str, config: dict | None = None) -> str | None:
    config = config or file_config()
    if not config.get("use_model_for_unknown", True):
        return None
    if not feature("file_tasks"):
        return None
    folders = sorted(allowed_folders(config))
    system = prompts().get("file") or "허용된 폴더만 고르세요."
    user = "파일 이름: " + filename + "\n허용 폴더:\n" + "\n".join(folders)
    try:
        raw = await chat(model("file"), system, user, temperature=0)
        choice = str(parse_json_object(raw).get("folder") or "")
    except (LLMError, ValueError, KeyError):
        return None
    choice = choice.replace("\\", "/").strip("/")
    if choice == "skip" or not destination_allowed(choice, set(folders)):
        return None
    return choice


def _unique_destination(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    return dest.with_name(f"{dest.stem}-{stamp}{dest.suffix}")


async def sort_inbox(apply: bool = False, root: Path | None = None) -> dict:
    config = file_config()
    root = init_tree(root)
    inbox = root / "00_Inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    moves = []
    for path in sorted(inbox.iterdir()):
        if not path.is_file():
            continue
        dest_name = plan_name(path.name, config)
        method = "rule"
        if dest_name is None:
            dest_name = await classify_unknown(path.name, config)
            method = "model" if dest_name else "skip"
        record = {"name": path.name, "dest": dest_name or "", "method": method, "applied": False}
        if dest_name and apply:
            target = _unique_destination(root / dest_name / path.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            path.replace(target)
            record["applied"] = True
            record["target"] = str(target)
        moves.append(record)
    report = {
        "root": str(root),
        "apply": apply,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "moves": moves,
    }
    ensure_runtime_dirs()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = DATA / "reports" / f"file-sort-{stamp}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    mirror = root / "reports" / out.name
    mirror.write_text(out.read_text(encoding="utf-8"), encoding="utf-8")
    report["report_path"] = str(out)
    return report


def render_sort_report(report: dict) -> str:
    lines = [f"파일 정리 ({'적용' if report.get('apply') else '예행'})"]
    moves = report.get("moves") or []
    if not moves:
        lines.append("00_Inbox 에 파일이 없습니다.")
    for item in moves:
        dest = item.get("dest") or "보류"
        state = "이동" if item.get("applied") else item.get("method")
        lines.append(f"- {item.get('name')} -> {dest} ({state})")
    if report.get("report_path"):
        lines.append("보고서: " + report["report_path"])
    return "\n".join(lines)


def _excluded(path: Path, exclude: set[str]) -> bool:
    return any(part in exclude for part in path.parts)


def build_catalog(roots: list[Path] | None = None) -> dict:
    config = file_config()
    exclude = set(config.get("exclude_dirs") or [])
    extensions = {str(item).lower() for item in config.get("catalog_extensions") or [".md", ".txt"]}
    if roots is None:
        roots = [file_root()]
        for extra in config.get("extra_catalog_roots") or []:
            roots.append(Path(str(extra)))
    documents = []
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.is_symlink():
                continue
            if path.suffix.lower() not in extensions or _excluded(path, exclude):
                continue
            try:
                raw = path.read_bytes()
            except OSError:
                continue
            documents.append(
                {
                    "path": str(path),
                    "name": path.name,
                    "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(),
                }
            )
    payload = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "count": len(documents),
        "documents": documents,
    }
    ensure_runtime_dirs()
    out = DATA / "reports" / "document-catalog.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    payload["report_path"] = str(out)
    return payload
