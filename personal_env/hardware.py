"""Hardware detection and profile selection."""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Hardware:
    ram_gb: float
    vram_gb: float
    disk_free_gb: float
    nvidia: bool
    gpu_name: str
    cpu_name: str

    def as_dict(self) -> dict:
        return asdict(self)


def _nvidia() -> tuple[bool, float, str]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return False, 0.0, ""
    try:
        result = subprocess.run(
            [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False, 0.0, ""
    line = (result.stdout or "").strip().splitlines()
    if result.returncode != 0 or not line:
        return False, 0.0, ""
    first = line[0]
    parts = [part.strip() for part in first.split(",")]
    name = parts[0] if parts else ""
    vram = 0.0
    if len(parts) > 1:
        try:
            vram = float(parts[1]) / 1024.0
        except ValueError:
            vram = 0.0
    return True, round(vram, 1), name


def detect_hardware() -> Hardware:
    import psutil

    ram = round(psutil.virtual_memory().total / 1024**3, 1)
    disk_path = "C:\\" if Path("C:\\").exists() else "/"
    disk = round(psutil.disk_usage(disk_path).free / 1024**3, 1)
    nvidia, vram, gpu_name = _nvidia()
    cpu_name = ""
    try:
        import platform

        cpu_name = platform.processor() or platform.machine()
    except Exception:
        cpu_name = ""
    return Hardware(ram, vram, disk, nvidia, gpu_name, cpu_name)


def load_profiles(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fits(spec: dict, hardware: Hardware) -> bool:
    requires = spec.get("requires") or {}
    if requires.get("nvidia") and not hardware.nvidia:
        return False
    if hardware.vram_gb < float(requires.get("vram_gb") or 0):
        return False
    if hardware.ram_gb < float(requires.get("ram_gb") or 0):
        return False
    if hardware.disk_free_gb < float(requires.get("disk_free_gb") or 0):
        return False
    return True


def select_profile(catalog: dict, hardware: Hardware, requested: str = "auto") -> tuple[str, str]:
    order = list(catalog.get("selection_order") or [])
    profiles = catalog.get("profiles") or {}
    if requested and requested != "auto":
        if requested not in profiles:
            raise KeyError(f"unknown profile: {requested}")
        if fits(profiles[requested], hardware):
            return requested, "요청한 프로필의 자원 조건을 만족합니다."
        for name in order:
            if name in profiles and fits(profiles[name], hardware):
                return name, (
                    f"요청한 '{requested}' 프로필은 디스크, 메모리, GPU 조건에 맞지 않아 "
                    f"'{name}' 프로필로 낮췄습니다."
                )
        if "light" in profiles:
            return "light", "조건에 맞는 상위 프로필이 없어 경량 프로필을 사용합니다."
        raise RuntimeError("no profile available")

    for name in order:
        spec = profiles.get(name)
        if spec and fits(spec, hardware):
            return name, "측정한 자원으로 만족하는 가장 높은 프로필입니다."
    if "light" in profiles:
        return "light", "측정값이 모든 조건보다 낮아 경량 프로필을 사용합니다."
    raise RuntimeError("profile catalog is empty")


def describe(hardware: Hardware, profile_name: str, spec: dict, reason: str) -> str:
    gpu = hardware.gpu_name or ("NVIDIA 없음" if not hardware.nvidia else "NVIDIA")
    models = spec.get("models") or {}
    features = spec.get("features") or {}
    enabled = [name for name, on in features.items() if on]
    disabled = [name for name, on in features.items() if not on]
    return "\n".join(
        [
            "자원 확인 결과",
            f"- 메모리: {hardware.ram_gb} GB",
            f"- GPU: {gpu}" + (f", VRAM {hardware.vram_gb} GB" if hardware.nvidia else ""),
            f"- 디스크 여유: {hardware.disk_free_gb} GB",
            f"- CPU: {hardware.cpu_name or '확인되지 않음'}",
            "",
            f"선택 프로필: {spec.get('label') or profile_name} ({profile_name})",
            f"사유: {reason}",
            spec.get("summary") or "",
            "",
            "모델 배치",
            f"- 분류: {models.get('classify')}",
            f"- 대화: {models.get('chat')}",
            f"- 명령 채널: {models.get('command')}",
            f"- 코드: {models.get('code')}",
            f"- 검색 답변: {models.get('search')}",
            f"- 검토: {models.get('review')}",
            f"- 파일 분류: {models.get('file')}",
            f"- 임베딩: {models.get('embed')}",
            f"- OpenClaw: {models.get('openclaw')}",
            f"- Whisper: {(spec.get('whisper') or {}).get('model')} / {(spec.get('whisper') or {}).get('device')} / {(spec.get('whisper') or {}).get('compute_type')}",
            "",
            "켜는 기능: " + ", ".join(enabled),
            "끄는 기능: " + ", ".join(disabled),
            "셸 직접 실행과 전원 종료는 기본값에서 꺼져 있습니다.",
        ]
    )
