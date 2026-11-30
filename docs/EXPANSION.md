# 확장

기본 설치 밖에 두는 항목입니다. 설치 스크립트는 이 항목을 자동으로 켜지 않습니다.

## 채널

`config/channels.json`에 채널 ID를 넣으면 역할이 고정됩니다. ID가 모두 비어 있으면 허용된 사용자의 메시지를 일반 채널로 처리합니다. `python -m personal_env service discord-init`은 `DISCORD_GUILD_ID`가 있을 때 general, command, workspace, search, logs 채널을 만듭니다.

## 검색

`config/search.json`의 speed, balanced, quality는 결과 수와 모델 역할을 바꿉니다. 검색 소스를 늘리려면 Vane 제공자를 추가합니다. SearXNG 엔진은 `docker/searxng` 설정을 바꿉니다. 학술 검색은 Vane 소스 목록에 넣는 방식으로 확장합니다.

## 클라우드 모델

이미지와 선택적 답변에만 Gemini, Hugging Face, OpenRouter 키를 사용합니다. 키는 `.env`에만 둡니다. 텍스트 대화의 기본 경로는 Ollama입니다.

## 장기 기억

기본 기억은 채널별 SQLite입니다. Qdrant를 쓰려면 `.env`의 `QDRANT_URL`과 `QDRANT_API_KEY`를 채운 뒤 별도 인덱서를 연결합니다. 설치 스크립트는 Qdrant 컬렉션을 만들지 않습니다.

## OpenClaw

게이트웨이 설치 이후 `openclaw configure --section channels`로 Discord, Telegram, Slack을 연결합니다. 웹 검색은 `ollama signin` 이후 `openclaw configure --section web`입니다. 도구 권한은 OpenClaw 온보딩의 보안 안내를 따른 뒤 필요한 범위만 엽니다.

## PC와 데스크톱

로컬 API는 `127.0.0.1`만 사용합니다. 전원 제어와 종료는 각각 `DESKTOP_POWER_ENABLED`, `DESKTOP_SHUTDOWN_ENABLED`가 true일 때만 열립니다. 원격 노출은 이 저장소의 기본 동작이 아닙니다.

## 파일 규칙

`config/file-tasks.json`의 확장자 규칙과 폴더 목록을 수정합니다. 모델은 그 목록 밖의 경로를 만들 수 없습니다. 문서 색인의 추가 루트는 `extra_catalog_roots`에 넣습니다. Whisper TXT를 색인하려면 출력 폴더를 추가 루트로 넣습니다.

## Whisper

모델 이름은 faster-whisper 계열입니다. `large-v3`가 기준입니다. 더 빠른 대안으로 `large-v3-turbo`를 `WHISPER_MODEL`에 넣을 수 있습니다. 언어를 자동 감지로 바꾸려면 `WHISPER_LANGUAGE=auto`입니다. 짧은 한 번 실행은 `whisper\transcribe_simple.py`입니다.

## 반복 작업

작업 스케줄러에 다음을 등록할 수 있습니다.

- 파일 예행: `python -m personal_env file sort`
- 문서 색인: `python -m personal_env file catalog`
- 전사: `whisper\Whisper.bat`

`-RegisterStartup`은 로그온 때 Discord, PC API, 데스크톱 API만 등록합니다. Whisper는 파일이 들어왔을 때 수동 실행이 기본입니다.
