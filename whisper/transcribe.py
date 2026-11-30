"""Lecture transcription with faster-whisper.

Reference behavior:
- model large-v3, CUDA, float16, language en, beam 5, VAD on
- recursive input scan, mirrored output folders
- SRT and TXT
- fingerprint index so a renamed file is not transcribed again
- P pause, R resume, X or Enter stop

The model, device, and folders follow config/active.json and environment variables.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from settings import resolve_whisper, whisper_root  # noqa: E402


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def add_nvidia_dlls() -> None:
    roots = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        python_root = Path(local) / "Python"
        if python_root.exists():
            roots.extend(python_root.glob("*/Lib/site-packages/nvidia"))
    roots.append(Path(sys.prefix) / "Lib" / "site-packages" / "nvidia")
    for root in roots:
        if not root.exists():
            continue
        for dll_dir in root.glob("*/bin"):
            if not dll_dir.is_dir():
                continue
            try:
                os.add_dll_directory(str(dll_dir))
            except (AttributeError, OSError):
                pass
            os.environ["PATH"] = str(dll_dir) + os.pathsep + os.environ.get("PATH", "")


def load_profile_whisper() -> tuple[dict, bool]:
    active = REPO_ROOT / "config" / "active.json"
    block = {
        "model": "large-v3",
        "device": "cuda",
        "compute_type": "float16",
        "language": "en",
        "beam_size": 5,
        "vad_filter": True,
    }
    nvidia = block["device"] == "cuda"
    if active.exists():
        try:
            payload = json.loads(active.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = {}
        if isinstance(payload.get("whisper"), dict):
            block.update(payload["whisper"])
        hardware = payload.get("hardware") or {}
        nvidia = bool(hardware.get("nvidia"))
    return resolve_whisper(block, nvidia=nvidia), nvidia


load_env_file(REPO_ROOT / ".env")
SETTINGS, NVIDIA = load_profile_whisper()
BASE_DIR = whisper_root()
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = BASE_DIR / "cache"
LOG_DIR = BASE_DIR / "logs"
INDEX_FILE = CACHE_DIR / "whisper_index.json"
LOG_FILE = LOG_DIR / "whisper.log"
SUPPORTED_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".aac", ".wma",
    ".mp4", ".mkv", ".avi", ".webm", ".mov", ".wmv", ".mpeg", ".mpg",
}
PROGRESS_UPDATE_INTERVAL = 10.0
FINGERPRINT_CHUNK_SIZE = 1024 * 1024
PAUSED = False
STOP_REQUESTED = False


def now_string() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(message: str) -> None:
    print(message)
    try:
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(f"[{now_string()}] {message}\n")
    except OSError:
        pass


def keyboard_control_worker() -> None:
    global PAUSED, STOP_REQUESTED
    if os.name != "nt":
        return
    import msvcrt

    while not STOP_REQUESTED:
        if msvcrt.kbhit():
            key = msvcrt.getwch()
            if key in ("\r", "\n", "x", "X"):
                STOP_REQUESTED = True
                print("\n\n[stop] X or Enter")
            elif key.lower() == "p":
                PAUSED = True
                print("\n\n[pause] P = pause / R = resume / X or Enter = stop")
            elif key.lower() == "r" and PAUSED:
                PAUSED = False
                print("\n\n[resume]")
        time.sleep(0.1)


def wait_if_paused() -> bool:
    while PAUSED and not STOP_REQUESTED:
        time.sleep(0.2)
    return not STOP_REQUESTED


def notify(title: str, message: str) -> None:
    try:
        from winotify import Notification
    except ImportError:
        print("[notify] winotify is not installed")
        return
    try:
        Notification(app_id="Whisper Transcriber", title=title, msg=message).show()
    except Exception as exc:
        print(f"[notify] {exc}")


def post_webhook(message: str) -> None:
    url = os.environ.get("DISCORD_WEBHOOK_LOGS", "").strip()
    if not url:
        return
    try:
        import urllib.request

        data = json.dumps({"content": message[:1800]}).encode("utf-8")
        request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(request, timeout=10).read()
    except Exception as exc:
        log(f"webhook failed: {exc}")


def format_duration(seconds) -> str:
    if seconds is None or seconds < 0:
        return "--:--:--"
    seconds = int(seconds)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"


def format_size(size_bytes: int) -> str:
    size = float(size_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}"
        size /= 1024
    return f"{size:.2f} TB"


def srt_time(seconds: float) -> str:
    ms = int(seconds * 1000)
    hours, ms = divmod(ms, 3600000)
    minutes, ms = divmod(ms, 60000)
    secs, ms = divmod(ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def get_fingerprint(file_path: Path) -> str:
    file_size = file_path.stat().st_size
    digest = hashlib.sha256()
    digest.update(str(file_size).encode("utf-8"))
    with file_path.open("rb") as handle:
        digest.update(handle.read(FINGERPRINT_CHUNK_SIZE))
        if file_size > FINGERPRINT_CHUNK_SIZE:
            handle.seek(max(0, file_size - FINGERPRINT_CHUNK_SIZE))
            digest.update(handle.read(FINGERPRINT_CHUNK_SIZE))
    return digest.hexdigest()


def load_index() -> dict:
    if not INDEX_FILE.exists():
        return {}
    try:
        data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log(f"index read failed, starting empty: {exc}")
        return {}
    return data if isinstance(data, dict) else {}


def save_index(index: dict) -> None:
    temporary = INDEX_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(INDEX_FILE)


def get_media_duration(file_path: Path):
    try:
        import av

        with av.open(str(file_path)) as container:
            if container.duration is not None:
                return container.duration / 1_000_000
    except Exception:
        return None
    return None


def scan_input_files() -> list[Path]:
    found = []
    for root, dirs, files in os.walk(INPUT_DIR):
        dirs[:] = [name for name in dirs if not name.startswith(".")]
        root_path = Path(root)
        for filename in files:
            path = root_path / filename
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
                found.append(path)
    return sorted(found, key=lambda item: str(item).lower())


def output_paths(input_file: Path) -> tuple[Path, Path]:
    relative = input_file.relative_to(INPUT_DIR)
    folder = OUTPUT_DIR / relative.parent
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{input_file.stem}.srt", folder / f"{input_file.stem}.txt"


def find_existing(index: dict, fingerprint: str):
    record = index.get(fingerprint)
    if not isinstance(record, dict):
        return None
    srt_file = Path(str(record.get("srt") or ""))
    txt_file = Path(str(record.get("txt") or ""))
    if srt_file.exists() and txt_file.exists():
        return srt_file, txt_file
    return None


def rename_result(existing_srt: Path, existing_txt: Path, target_srt: Path, target_txt: Path) -> None:
    target_srt.parent.mkdir(parents=True, exist_ok=True)
    if existing_srt.resolve() != target_srt.resolve():
        if target_srt.exists():
            target_srt.unlink()
        existing_srt.rename(target_srt)
    if existing_txt.resolve() != target_txt.resolve():
        if target_txt.exists():
            target_txt.unlink()
        existing_txt.rename(target_txt)


def write_outputs(srt_file: Path, txt_file: Path, segments) -> int:
    count = 0
    with srt_file.open("w", encoding="utf-8-sig") as srt, txt_file.open("w", encoding="utf-8-sig") as txt:
        for segment in segments:
            text = segment.text.strip()
            if not text:
                continue
            count += 1
            srt.write(f"{count}\n{srt_time(segment.start)} --> {srt_time(segment.end)}\n{text}\n\n")
            txt.write(text + "\n")
    return count


def load_model():
    add_nvidia_dlls()
    from faster_whisper import WhisperModel

    print("=" * 60)
    print(
        f"Whisper {SETTINGS['model']}  loading  "
        f"device={SETTINGS['device']} compute={SETTINGS['compute_type']} "
        f"language={SETTINGS['language'] or 'auto'}"
    )
    print("=" * 60)
    try:
        model = WhisperModel(SETTINGS["model"], device=SETTINGS["device"], compute_type=SETTINGS["compute_type"])
    except Exception as exc:
        if SETTINGS["device"] == "cpu":
            raise
        print(f"CUDA load failed, retrying on CPU int8: {exc}")
        SETTINGS["device"] = "cpu"
        SETTINGS["compute_type"] = "int8"
        model = WhisperModel(SETTINGS["model"], device="cpu", compute_type="int8")
    print("model ready")
    return model


def print_progress(current_audio, total_duration, started, last_audio, last_time) -> None:
    elapsed = time.time() - started
    average_speed = current_audio / elapsed if elapsed > 0 else 0
    delta_audio = current_audio - last_audio
    delta_time = time.time() - last_time
    recent_speed = delta_audio / delta_time if delta_time > 0 and delta_audio > 0 else 0
    if average_speed and recent_speed:
        speed = average_speed * 0.4 + recent_speed * 0.6
    else:
        speed = average_speed or recent_speed
    if not total_duration:
        print(f"position     : {format_duration(current_audio)}")
        print(f"elapsed      : {format_duration(elapsed)}")
        return
    progress = min(100.0, (current_audio / total_duration) * 100.0)
    remaining = max(0.0, total_duration - current_audio)
    remaining_seconds = remaining / speed if speed else None
    eta_clock = "--:--:--"
    if remaining_seconds is not None:
        eta_clock = (datetime.now() + timedelta(seconds=remaining_seconds)).strftime("%H:%M:%S")
    filled = int(30 * progress / 100)
    bar = "█" * filled + "░" * (30 - filled)
    print(f"progress     : {progress:6.1f}% [{bar}]")
    print(f"elapsed      : {format_duration(elapsed)}")
    print(f"position     : {format_duration(current_audio)} / {format_duration(total_duration)}")
    if speed:
        print(f"speed        : {speed:.2f}x realtime")
    print(f"eta          : {format_duration(remaining_seconds)}")
    print(f"finish       : {eta_clock}")
    print()


def transcribe_file(model, input_file: Path, duration):
    kwargs = {
        "beam_size": int(SETTINGS["beam_size"]),
        "vad_filter": bool(SETTINGS["vad_filter"]),
        "condition_on_previous_text": True,
    }
    if SETTINGS["language"]:
        kwargs["language"] = SETTINGS["language"]
    generator, info = model.transcribe(str(input_file), **kwargs)
    segments = []
    started = time.time()
    last_time = started
    last_audio = 0.0
    for segment in generator:
        if not wait_if_paused():
            break
        segments.append(segment)
        current = max(0.0, float(segment.end))
        now = time.time()
        near_end = bool(duration) and current >= duration * 0.999
        if near_end or now - last_time >= PROGRESS_UPDATE_INTERVAL:
            print_progress(current, duration, started, last_audio, last_time)
            last_time = now
            last_audio = current
    return segments, info


def main() -> int:
    for directory in (INPUT_DIR, OUTPUT_DIR, CACHE_DIR, LOG_DIR):
        directory.mkdir(parents=True, exist_ok=True)
    print(f"root         : {BASE_DIR}")
    print(f"input        : {INPUT_DIR}")
    print(f"output       : {OUTPUT_DIR}")
    files = scan_input_files()
    if not files:
        print("input is empty")
        print(INPUT_DIR)
        return 0
    model = load_model()
    index = load_index()
    print(f"files        : {len(files)}")
    worker = threading.Thread(target=keyboard_control_worker, daemon=True)
    worker.start()
    completed = processed = failed = 0
    for number, input_file in enumerate(files, 1):
        if STOP_REQUESTED:
            break
        print("=" * 60)
        print(f"[{number}/{len(files)}] {input_file.name}")
        print("=" * 60)
        try:
            file_size = input_file.stat().st_size
            fingerprint = get_fingerprint(input_file)
            srt_file, txt_file = output_paths(input_file)
            duration = get_media_duration(input_file)
            print(f"size         : {format_size(file_size)}")
            print(f"duration     : {format_duration(duration)}")
            print(f"path         : {input_file}")
            if srt_file.exists() and txt_file.exists():
                index[fingerprint] = {
                    "input": str(input_file),
                    "srt": str(srt_file),
                    "txt": str(txt_file),
                    "completed_at": now_string(),
                    "model": SETTINGS["model"],
                }
                save_index(index)
                print("already complete")
                completed += 1
                continue
            existing = find_existing(index, fingerprint)
            if existing:
                rename_result(existing[0], existing[1], srt_file, txt_file)
                index[fingerprint] = {
                    "input": str(input_file),
                    "srt": str(srt_file),
                    "txt": str(txt_file),
                    "completed_at": now_string(),
                    "model": SETTINGS["model"],
                }
                save_index(index)
                print("reused existing transcript for the same media")
                completed += 1
                continue
            print(f"start        : {now_string()}")
            started = time.time()
            segments, info = transcribe_file(model, input_file, duration)
            if STOP_REQUESTED and not segments:
                break
            write_outputs(srt_file, txt_file, segments)
            elapsed = time.time() - started
            index[fingerprint] = {
                "input": str(input_file),
                "srt": str(srt_file),
                "txt": str(txt_file),
                "completed_at": now_string(),
                "file_size": file_size,
                "duration": duration,
                "model": SETTINGS["model"],
                "device": SETTINGS["device"],
                "language": getattr(info, "language", SETTINGS["language"]),
            }
            save_index(index)
            print(f"detected     : {info.language} ({info.language_probability:.1%})")
            print(f"segments     : {len(segments)}")
            print(f"elapsed      : {format_duration(elapsed)}")
            if duration and elapsed > 0:
                print(f"speed        : {duration / elapsed:.2f}x realtime")
            print(f"SRT          : {srt_file}")
            print(f"TXT          : {txt_file}")
            completed += 1
            processed += 1
        except Exception as exc:
            failed += 1
            log(f"failed: {input_file}")
            log(f"error: {exc}")
    summary = (
        f"Whisper done. files={len(files)} completed={completed} "
        f"new={processed} failed={failed} model={SETTINGS['model']}"
    )
    print("=" * 60)
    print(summary)
    print(OUTPUT_DIR)
    print(LOG_FILE)
    notify("Whisper finished", summary)
    post_webhook(summary)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
