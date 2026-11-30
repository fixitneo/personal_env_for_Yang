"""Short transcription path.

Same model contract as the original one-pass script: faster-whisper, English,
beam 5, VAD, SRT and TXT. It does not keep a fingerprint index.
Use transcribe.py for resume, rename detection, and progress.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from transcribe import (  # noqa: E402
    INPUT_DIR,
    OUTPUT_DIR,
    SETTINGS,
    SUPPORTED_EXTENSIONS,
    add_nvidia_dlls,
    load_model,
    output_paths,
    srt_time,
)


def main() -> int:
    add_nvidia_dlls()
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(
        path for path in INPUT_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if not files:
        print(f"no media in {INPUT_DIR}")
        return 0
    model = load_model()
    for number, input_file in enumerate(files, 1):
        srt_file, txt_file = output_paths(input_file)
        if srt_file.exists() and txt_file.exists():
            print(f"[{number}/{len(files)}] skip {input_file.name}")
            continue
        print(f"[{number}/{len(files)}] {input_file.name}")
        started = time.time()
        kwargs = {
            "beam_size": int(SETTINGS["beam_size"]),
            "vad_filter": bool(SETTINGS["vad_filter"]),
            "condition_on_previous_text": True,
        }
        if SETTINGS["language"]:
            kwargs["language"] = SETTINGS["language"]
        segments, info = model.transcribe(str(input_file), **kwargs)
        segments = list(segments)
        with srt_file.open("w", encoding="utf-8-sig") as srt, txt_file.open("w", encoding="utf-8-sig") as txt:
            written = 0
            for segment in segments:
                text = segment.text.strip()
                if not text:
                    continue
                written += 1
                srt.write(f"{written}\n{srt_time(segment.start)} --> {srt_time(segment.end)}\n{text}\n\n")
                txt.write(text + "\n")
        print(f"language {info.language} {info.language_probability:.1%} in {(time.time() - started) / 60:.1f} min")
        print(srt_file)
        print(txt_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
