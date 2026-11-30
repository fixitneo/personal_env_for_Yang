"""First-run explanation. Scenarios, then expansion, then resource configuration."""

from __future__ import annotations

from personal_env.config import DOCS


def read_doc(name: str) -> str:
    path = DOCS / name
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def opening() -> str:
    return "\n\n".join(
        part.strip()
        for part in (read_doc("SCENARIOS.md"), read_doc("EXPANSION.md"), read_doc("NEXT_STEP.md"))
        if part.strip()
    )


def short_reply() -> str:
    return (
        "로컬 모델이 Discord로 답하고, 검색은 출처가 있을 때만 답합니다. "
        "PC 조작은 OpenClaw가 맡고, 로컬 기능은 승인 뒤에만 실행합니다. "
        "파일 정리와 Whisper 전사는 프로필에 맞는 모델을 씁니다. "
        "확장 항목은 채널, 검색 모드, 클라우드 키, Qdrant, OpenClaw 채널입니다. "
        "다음 단계는 메모리, GPU, 디스크를 확인한 뒤 모델과 기능을 정하는 것입니다. "
        "자세한 흐름은 docs/SCENARIOS.md 입니다."
    )
