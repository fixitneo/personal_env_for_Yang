# Personal Environment

Windows PC에 로컬 모델, Discord 출력, 근거 검색, OpenClaw, 파일 정리, Whisper 전사, 이미지 인식·생성을 설치하는 저장소입니다.

종합 설명서는 [`docs/MANUAL.md`](docs/MANUAL.md)입니다.

처음 실행은 기능을 설치하기 전에 파이프라인 시나리오와 확장 범위를 출력합니다. 그 다음 이 PC의 메모리, GPU, 디스크를 확인하고 모델과 기능을 구성합니다.

## 실행

```powershell
git clone https://github.com/fixitneo/personal_env_for_Yang.git
cd personal_env_for_Yang
powershell -ExecutionPolicy Bypass -File .\installer\setup.ps1
```

설명만 출력:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\setup.ps1 -ExplainOnly
```

프로필을 지정:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\setup.ps1 -Profile compact
```

확인 질문을 생략:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\setup.ps1 -Yes
```

## 직접 넣는 값

`.env`에 다음만 채우면 됩니다.

- `DISCORD_TOKEN`
- `DISCORD_ALLOWED_USER_IDS`
- 채널을 자동으로 만들 경우 `DISCORD_GUILD_ID`
- 이미지 해석을 쓸 경우 `GEMINI_API_KEY` 또는 `OPENROUTER_API_KEY`

PC 토큰과 데스크톱 토큰은 설치 때 생성됩니다. Ollama 모델, Whisper 모델, 검색, 파일 폴더는 자원 측정 결과로 정해집니다.

## 설치 후

```powershell
.\scripts\start-search.ps1
.\scripts\start-all.ps1
.\whisper\Whisper.bat
python -m personal_env status
```

설정 대시보드는 http://127.0.0.1:8787 입니다. 저장은 디스크에 기록하고, 저장하고 적용은 다음 요청부터 그 값을 사용합니다.

미디어 파일은 `C:\Whisper\input` 또는 `%USERPROFILE%\Whisper\input`에 넣습니다. 결과는 `output`의 SRT와 TXT입니다.

## 문서

| 문서 | 내용 |
| --- | --- |
| `docs/MANUAL.md` | 설치, 대시보드, 이미지, 운영 전체 |
| `docs/SCENARIOS.md` | 입력부터 출력까지의 시나리오 |
| `docs/EXPANSION.md` | 기본 설치 이후 확장 |
| `docs/NEXT_STEP.md` | 자원 확인과 프로필 구성 |
| `docs/REFERENCE_STACK.md` | 기준 하드웨어, Ollama 모델, 포트 |
| `docs/WHISPER.md` | faster-whisper 모델과 bat, py |
| `docs/DISCORD_PIPELINE.md` | Discord 출력 |
| `docs/SEARCH.md` | Vane과 SearXNG |
| `docs/OPENCLAW.md` | PC 조작 게이트웨이 |
| `docs/FILE_TASKS.md` | Inbox 정리와 문서 색인 |
| `docs/HARDWARE_PROFILES.md` | 프로필 조건 |
| `docs/SECURITY.md` | 기본으로 꺼 두는 기능 |
| `docs/ARCHITECTURE.md` | 프로세스 구성 |

## 테스트

```powershell
python -m unittest discover -s tests -v
```
