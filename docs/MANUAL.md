# 종합 설명서

이 문서는 로컬 모델, Discord, 검색, PC 조작, 파일 정리, Whisper, 이미지 인식·생성, 설정 대시보드를 한 대의 Windows PC에 설치하고 운영하는 기준 문서입니다.

## 1. 처음 실행할 때 읽는 순서

설치 스크립트는 파일을 받기 전에 다음 순서로 출력합니다.

1. 파이프라인 시나리오 (`docs/SCENARIOS.md`)
2. 확장 범위 (`docs/EXPANSION.md`)
3. 이 PC의 메모리, GPU, 디스크를 측정한 뒤 모델과 기능을 정한다는 안내 (`docs/NEXT_STEP.md`)

측정이 끝나면 `config/active.json`에 프로필이 기록됩니다. 이후 변경은 대시보드에서 저장하고 적용합니다.

## 2. 설치

필요 항목은 Python 3.11 이상, Ollama, 검색을 쓸 경우 Docker입니다. NVIDIA GPU가 있으면 Whisper CUDA 라이브러리와 비전 모델을 함께 받습니다.

```powershell
git clone https://github.com/fixitneo/personal_env_for_Yang.git
cd personal_env_for_Yang
powershell -ExecutionPolicy Bypass -File .\installer\setup.ps1
```

설명만 보고 설치하지 않으려면 `-ExplainOnly`를 붙입니다. 질문을 생략하려면 `-Yes`를 붙입니다. 프로필을 고정하려면 `-Profile compact`처럼 지정합니다. 조건에 맞지 않으면 더 낮은 프로필로 내려가고 그 이유가 출력됩니다.

설치가 끝나면 `.env`에 다음을 넣습니다.

| 키 | 용도 |
| --- | --- |
| `DISCORD_TOKEN` | Discord 봇 |
| `DISCORD_ALLOWED_USER_IDS` | 쉼표로 구분한 사용자 ID. 비어 있으면 봇이 시작하지 않습니다. |
| `DISCORD_GUILD_ID` | 채널 자동 생성에만 사용 |
| `GEMINI_API_KEY` | 이미지 인식·생성의 클라우드 보조 |
| `OPENROUTER_API_KEY` | 이미지 인식 보조 |
| `DASHBOARD_TOKEN` | 비워 두면 이 PC의 localhost만 대시보드에 접속합니다. |

`PC_AGENT_TOKEN`과 `DESKTOP_TOKEN`은 설치 때 생성됩니다. 비밀 값은 저장소에 커밋하지 않습니다.

## 3. 기동

```powershell
.\scripts\start-search.ps1
.\scripts\start-all.ps1
```

`start-all.ps1`은 PC API, 데스크톱 API, Discord 봇, 설정 대시보드를 각각 띄웁니다.

| 주소 | 역할 |
| --- | --- |
| http://127.0.0.1:8787 | 설정 대시보드 |
| http://127.0.0.1:8765 | PC 기능 API |
| http://127.0.0.1:5000 | 데스크톱 API |
| http://127.0.0.1:11434 | Ollama |
| http://127.0.0.1:8888 | SearXNG |
| http://127.0.0.1:3000 | 이미 실행 중인 Vane이 있으면 검색에 사용 |
| http://127.0.0.1:8188 | ComfyUI. 이미지 생성에 사용하며 설치 스크립트는 띄우지 않습니다. |
| 18789 | OpenClaw 게이트웨이 |

상태 확인:

```powershell
python -m personal_env status
python -m personal_env explain
```

## 4. 하드웨어 프로필

측정 순서는 워크스테이션, 균형, 소형, 경량입니다.

| 프로필 | 조건 | 대화·OpenClaw | 명령 | 코드 | 비전 | Whisper |
| --- | --- | --- | --- | --- | --- | --- |
| workstation | NVIDIA, VRAM 16GB, RAM 48GB, 여유 48GB | llama3.1:8b | qwen2.5:32b | phi4 | qwen2.5vl:7b | large-v3 CUDA float16 |
| balanced | RAM 32GB, 여유 30GB | llama3.1:8b | qwen2.5:14b | qwen2.5-coder:7b | qwen2.5vl:7b | medium |
| compact | RAM 16GB, 여유 18GB | llama3.1:8b | llama3.1:8b | qwen2.5:7b | qwen2.5vl:3b | small int8 |
| light | RAM 8GB, 여유 8GB | llama3.2:3b | llama3.2:3b | llama3.2:3b | moondream | base CPU int8 |

기준 워크스테이션은 Ryzen 9 7950X3D, 메모리 64GB, RTX 4080 SUPER 16GB입니다. 32B 가중치는 16GB VRAM보다 커서 일부 레이어가 시스템 메모리로 넘어갑니다.

16GB GPU에서는 큰 작업을 하나씩만 올립니다.

- 명령 답변 전후에 `ollama stop qwen2.5:32b`
- Whisper `large-v3`와 Flux 생성은 서로 다른 시각에 실행
- 비전 `qwen2.5vl:7b`는 약 6GB입니다. 32B가 올라간 상태에서는 내립니다.

OpenClaw는 64k 이상 문맥을 권장하므로 기본 모델은 8B 또는 경량의 3B입니다. 32B는 명령 채널용입니다.

## 5. 설정 대시보드

브라우저에서 http://127.0.0.1:8787 을 엽니다.

화면에서 바꿀 수 있는 항목은 프로필, 역할별 모델, 기능 스위치, 이미지 인식·생성 순서, ComfyUI 주소와 워크플로, Whisper, 검색 모드, Discord 채널 ID, 파일 루트, `.env`의 연결 값입니다.

버튼은 세 가지입니다.

| 버튼 | 동작 |
| --- | --- |
| 다시 읽기 | 디스크의 현재 파일을 화면에 올립니다. |
| 저장 | `config/*.json`과 `.env`에 기록합니다. |
| 저장하고 적용 | 저장한 뒤 `data/applied.json`에 적용 시각을 남깁니다. |

서비스는 요청마다 설정 파일을 다시 읽습니다. 저장하고 적용한 내용은 다음 Discord 메시지, 다음 이미지 호출, 다음 Whisper 실행부터 반영됩니다. 이미 떠 있는 OpenClaw의 모델만 예외입니다. OpenClaw 모델을 바꾼 뒤에는 다음을 실행합니다.

```text
ollama launch openclaw --model <models.openclaw> --yes
```

비밀 입력칸이 비어 있으면 기존 토큰을 유지합니다. 새 값을 입력하면 그 값으로 바뀝니다.

`이 프로필 기본값 불러오기`는 선택한 프로필의 모델, 기능, Whisper, 비전 모델 이름을 화면에만 채웁니다. 디스크에 남기려면 저장하고 적용을 누릅니다.

`DASHBOARD_TOKEN`이 있으면 화면 오른쪽 칸에 같은 값을 입력합니다. 토큰이 없으면 이 PC의 localhost만 접속할 수 있고, 다른 주소는 거부합니다.

## 6. Discord 출력

허용된 사용자의 메시지만 처리합니다.

| 입력 | 경로 |
| --- | --- |
| 일반 채널 | 분류 후 대화, 검색, 코드, 파일, PC |
| 명령 채널 | 명령 모델로 바로 답변 |
| 검색 채널 | 출처가 있을 때만 답변 |
| 이미지 첨부 | 인식 순서대로 설명 |
| `!image 프롬프트` | 생성 순서대로 이미지를 만들어 첨부 |
| `!search 질문` | 검색 |
| `!approve 코드` | 대기 중인 PC 기능 실행 |
| `!status` | 프로필과 모델 |
| `!explain` | 짧은 시나리오 |

채널 ID가 모두 비어 있으면 허용된 사용자의 메시지를 일반 채널로 봅니다. ID를 직접 넣거나, 봇에 채널 관리 권한이 있을 때 다음으로 만듭니다.

```powershell
python -m personal_env service discord-init
```

PC 조작의 기본 경로는 OpenClaw입니다. 로컬 기능은 승인 코드가 있기 전에 실행하지 않습니다. 원문 셸과 전원 종료는 기능 스위치가 꺼진 상태가 기본입니다.

## 7. 검색

검색은 출처가 있는 답만 성공입니다.

1. Vane `127.0.0.1:3000` `/api/search`가 본문과 http 출처를 주면 그 결과를 사용합니다.
2. 아니면 SearXNG JSON을 사용합니다.
3. 출처가 없으면 `검색 근거 없음`을 반환합니다.
4. 답변 끝의 출처 목록은 검색 모듈이 붙입니다. 모델이 만든 주소는 목록에 넣지 않습니다.

모드 `speed`, `balanced`, `quality`는 결과 수와 답변 모델 역할만 바꿉니다. 대시보드의 검색 기본 모드로 저장합니다.

## 8. 이미지 인식

인식 제공자 기본 순서는 `ollama`, `gemini`, `openrouter`입니다. 앞 단계가 실패하면 다음 단계로 넘어갑니다.

Ollama 요청에는 이미지 바이트의 base64가 `images` 필드로 들어갑니다. 텍스트만 보내는 대체 경로는 쓰지 않습니다.

| 프로필 | 비전 모델 | 받는 방법 |
| --- | --- | --- |
| workstation, balanced | qwen2.5vl:7b | `ollama pull qwen2.5vl:7b` |
| compact | qwen2.5vl:3b | `ollama pull qwen2.5vl:3b` |
| light | moondream | `ollama pull moondream` |

`qwen2.5vl:7b`는 문서, 화면, 표, OCR에 쓰는 기본 모델입니다. 설치 스크립트의 모델 받기에 프로필의 `pull` 목록이 포함됩니다. 대시보드에서 비전 모델 이름을 바꾸면 다음 인식부터 그 이름을 사용합니다. 가중치가 없으면 Ollama가 실패하고, 다음 제공자로 넘어갑니다.

Gemini와 OpenRouter는 해당 키가 있을 때만 시도합니다.

## 9. 이미지 생성

생성 기능은 워크스테이션과 균형 프로필에서 켜집니다. 소형과 경량은 꺼 두고, 대시보드의 `image_generate`로 켤 수 있습니다.

기본 순서는 `comfyui`, `gemini`입니다.

### ComfyUI

ComfyUI는 사용자가 따로 설치합니다. 기본 주소는 `http://127.0.0.1:8188`입니다.

워크플로 값은 두 가지입니다.

| 값 | 필요한 파일 | 용도 |
| --- | --- | --- |
| `checkpoint` | 체크포인트 파일 이름 하나 | SDXL, SD 1.5 등 단일 체크포인트 |
| `flux` | `flux1-schnell.safetensors`, `clip_l.safetensors`, `t5xxl_fp8_e4m3fn.safetensors`, `ae.safetensors` | FLUX.1 schnell |

파일 이름은 ComfyUI 모델 폴더에 있는 이름과 같아야 합니다. 대시보드의 체크포인트 칸과 Flux 파일 이름은 `config/image.json`에 있습니다. Flux 파일 이름을 바꿀 때는 그 JSON을 직접 수정하거나, 이후 대시보드에서 같은 키를 유지한 채 저장합니다. 현재 화면의 Flux 파일 칸은 예시 값 `flux_unet`, `flux_clip_l`, `flux_t5`, `flux_vae`를 저장 시 유지합니다.

16GB GPU의 기본 생성 후보는 FLUX.1 schnell입니다. steps 4, cfg 1이 예시 값입니다. 체크포인트 워크플로는 steps를 20 전후로 올립니다.

생성 파일은 `output_dir`에 `시각-제공자.png`로 저장됩니다. 기본 폴더는 `%USERPROFILE%\PersonalEnv\02_Vault\images`입니다. Discord `!image 설명`은 그 파일을 채널에 첨부합니다.

Gemini 이미지 모델 기본값은 `gemini-2.5-flash-image`입니다. 키가 있고 ComfyUI가 실패할 때 사용합니다.

다른 생성 엔진을 붙일 때는 `personal_env/image_router.py`의 `GENERATE_PROVIDERS`와 `generate_order`에 이름을 추가합니다. 워크플로 JSON은 `personal_env/image_workflows.py`에 함수로 추가합니다.

## 10. OpenClaw

```text
ollama launch openclaw --model llama3.1:8b --yes
openclaw configure --section channels
openclaw configure --section web
openclaw gateway stop
```

웹 검색은 `ollama signin` 이후 연결합니다. HomeAgent Discord 봇과 OpenClaw에 같은 봇 토큰을 동시에 넣지 않습니다. PC 조작 채널은 OpenClaw, 대화·검색·코드·이미지 채널은 이 저장소의 봇이 담당합니다.

스킬은 ClawHub에서 범위를 확인한 뒤 설치합니다. 검사 스킬을 먼저 두고, 검색 요약, GitHub, 일정처럼 입출력이 분명한 항목을 고정합니다. 설치 스크립트는 스킬을 자동으로 받지 않습니다.

## 11. Whisper

```text
whisper\Whisper.bat
```

`C:\Whisper`가 있으면 그 폴더를 사용합니다. 없으면 `%USERPROFILE%\Whisper`를 만듭니다.

기준 전사는 faster-whisper `large-v3`, CUDA, float16, 언어 `en`, beam 5, VAD입니다. `transcribe.py`는 하위 폴더를 유지하고, 같은 매체는 지문으로 건너뜁니다. `transcribe_simple.py`는 색인 없이 한 번 전사합니다.

`P`는 일시정지, `R`은 재개, `X` 또는 Enter는 중지입니다. 완료 요약만 Discord 웹훅으로 보낼 수 있습니다. 전사 본문은 보내지 않습니다.

언어를 자동으로 하려면 대시보드의 Whisper 언어에 `auto`를 넣고 저장합니다.

## 12. 파일 정리

```powershell
python -m personal_env file init
python -m personal_env file sort
python -m personal_env file sort --apply
python -m personal_env file catalog
```

`00_Inbox`만 분류합니다. 확장자 규칙이 우선이고, 규칙이 없는 파일만 파일 모델이 허용된 폴더 이름을 고릅니다. 목록 밖의 경로는 이동하지 않습니다. 기본 실행은 예행입니다.

반복 등록 후보는 파일 예행, 문서 색인, Whisper 배치입니다. `-RegisterStartup`은 로그온 때 API와 Discord, 대시보드만 등록합니다.

## 13. 시나리오

1. 일반 대화는 분류 모델 다음 대화 모델이 Discord로 답합니다.
2. 근거가 필요한 질문은 Vane 또는 SearXNG 출처가 있을 때만 답합니다.
3. 코드 요청은 코드 모델이 답하고, 워크스테이션에서는 검토 모델이 한 번 더 봅니다.
4. PC 요청은 기능 이름과 승인 코드로 남고, 상시 조작은 OpenClaw가 담당합니다.
5. 이미지 첨부는 비전 모델이 설명합니다.
6. `!image`는 ComfyUI 또는 Gemini가 이미지를 만들고 Discord에 첨부합니다.
7. 강의 영상은 Whisper가 SRT와 TXT를 만들고, 필요하면 8B가 그 텍스트를 요약합니다.
8. Inbox 파일은 규칙과 파일 모델이 폴더를 정하고, 보고서는 Discord 웹훅으로 보낼 수 있습니다.

## 14. 설정 파일

| 파일 | 내용 |
| --- | --- |
| `config/active.json` | 프로필, 모델, 기능, Whisper. 생성본이라 커밋하지 않습니다. |
| `config/image.json` | 인식·생성 순서, ComfyUI, 출력 폴더 |
| `config/search.json` | 검색 모드 |
| `config/channels.json` | Discord 채널 ID |
| `config/prompts.json` | 역할 지시문 |
| `config/file-tasks.json` | 폴더와 확장자 규칙 |
| `config/hardware-profiles.json` | 프로필 조건과 기본값. 저장소에 포함됩니다. |
| `.env` | 토큰과 주소 |

예시 파일은 `config/*.example.json`과 `config/env.example`입니다. 대시보드 저장은 예시가 아니라 실제 파일에 기록합니다.

## 15. 보안

- 대시보드, PC API, 데스크톱 API, 검색, Ollama의 새 설치 기본 바인딩은 `127.0.0.1`입니다.
- Discord는 허용 목록 밖 사용자를 무시합니다.
- 이미지 생성과 PC 실행은 기능 스위치로 닫을 수 있습니다.
- 위험 셸 문구는 거부합니다.
- 검색 출처는 http와 https만 인정합니다.
- 전사 색인, 승인 파일, 생성 이미지, `.env`는 커밋하지 않습니다.

## 16. 시험

```powershell
python -m unittest discover -s tests -t . -v
```

이 명령은 하드웨어 선택, 검색 출처 필터, Whisper 장치 결정, 이미지 요청 본문, ComfyUI 워크플로, 설정 저장 시 비밀 값 유지를 확인합니다. Ollama와 ComfyUI가 켜져 있어야 하는 호출은 포함하지 않습니다.

## 17. 문서 지도

| 문서 | 내용 |
| --- | --- |
| 이 문서 | 설치부터 운영까지 |
| `docs/SCENARIOS.md` | 시나리오 원문 |
| `docs/EXPANSION.md` | 자동 설치하지 않는 확장 |
| `docs/REFERENCE_STACK.md` | 기준 PC의 측정값 |
| `docs/WHISPER.md` | 전사 세부 |
| `docs/SEARCH.md` | 검색 파사드 |
| `docs/OPENCLAW.md` | 게이트웨이 |
| `docs/FILE_TASKS.md` | Inbox |
| `docs/SECURITY.md` | 기본으로 꺼 두는 기능 |
| `docs/ARCHITECTURE.md` | 프로세스 목록 |
