# Whisper

음성·영상 전사는 Ollama 모델과 별도입니다. 구현은 faster-whisper입니다.

## 기준 실행

| 항목 | 값 |
| --- | --- |
| 모델 | `large-v3` |
| 장치 | `cuda` |
| 계산 | `float16` |
| 언어 | `en` |
| beam | 5 |
| VAD | 사용 |
| 문맥 | 이전 텍스트 조건 사용 |
| 입력 | `WHISPER_ROOT\input` 재귀 |
| 출력 | 같은 상대 경로의 `.srt`, `.txt` |
| 색인 | `cache\whisper_index.json` |
| 로그 | `logs\whisper.log` |

기준 폴더는 `C:\Whisper`입니다. 그 폴더가 없으면 `%USERPROFILE%\Whisper`를 만듭니다. `WHISPER_ROOT`로 바꿀 수 있습니다.

## 실행 파일

| 파일 | 역할 |
| --- | --- |
| `whisper\Whisper.bat` | 루트를 정하고 `transcribe.py`를 실행 |
| `whisper\transcribe.py` | 색인, 진행률, 일시정지, 이어하기, 완료 알림 |
| `whisper\transcribe_simple.py` | 색인 없이 한 폴더만 한 번 전사 |
| `whisper\settings.py` | 프로필과 환경 변수로 모델과 장치를 결정 |
| `whisper\requirements.txt` | CUDA용 faster-whisper, PyAV, winotify, CUDA 라이브러리 |
| `whisper\requirements-cpu.txt` | CPU용 최소 의존성 |

조작 키는 `P` 일시정지, `R` 재개, `X` 또는 Enter 중지입니다.

지원 확장자는 mp3, wav, m4a, flac, ogg, opus, aac, wma, mp4, mkv, avi, webm, mov, wmv, mpeg, mpg입니다.

## 프로필별 모델

| 프로필 | 모델 | 장치 | 계산 |
| --- | --- | --- | --- |
| workstation | large-v3 | cuda | float16 |
| balanced | medium | auto | float16, GPU가 없으면 CPU int8 |
| compact | small | auto | int8 |
| light | base | cpu | int8 |

`auto`는 NVIDIA GPU가 있으면 CUDA, 없으면 CPU int8입니다. CUDA 적재가 실패하면 CPU int8로 한 번 다시 시도합니다.

직접 지정:

```text
WHISPER_MODEL=large-v3
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=float16
WHISPER_LANGUAGE=en
```

`WHISPER_LANGUAGE=auto`이면 언어를 고정하지 않습니다. 기준 강의 전사는 영어 고정입니다.

선택 모델로 `large-v3-turbo`를 넣을 수 있습니다. 기본값은 기준 환경과 같은 `large-v3`입니다.

## 결과 전달

전사가 끝나면 데스크톱 알림을 띄웁니다. `.env`에 `DISCORD_WEBHOOK_LOGS`가 있으면 건수와 모델 이름만 보냅니다. 전사 본문은 웹훅으로 보내지 않습니다.

같은 파일은 크기와 앞뒤 1MB 지문으로 구분합니다. 이름만 바뀌면 기존 SRT와 TXT를 새 이름으로 옮기고 모델을 다시 호출하지 않습니다.

## 설치

워크스테이션과 NVIDIA 프로필:

```text
.venv\Scripts\python.exe -m pip install -r whisper\requirements.txt
```

CPU 프로필:

```text
.venv\Scripts\python.exe -m pip install -r whisper\requirements-cpu.txt
```

가중치는 첫 실행 때 Hugging Face의 faster-whisper 저장소에서 받습니다. Ollama `ollama pull` 대상이 아닙니다.
