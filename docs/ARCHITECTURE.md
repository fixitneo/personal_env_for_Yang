# 구성

```text
Discord 또는 CLI
  -> 허용 사용자, 채널 역할
  -> 분류 모델
  -> 대화 | 명령 | 코드 | 검색 | 파일 | PC 기능
검색: Vane :3000, 실패 시 SearXNG :8888, 출처가 있을 때만 답변
PC: OpenClaw 게이트웨이, 승인된 로컬 기능은 :8765
데스크톱: :5000, 잠금과 미디어와 앱 실행
파일: 00_Inbox 규칙과 허용 폴더
전사: faster-whisper, input -> output
기억: data/memory.sqlite
```

모델과 기능 스위치는 `config/active.json`에 있습니다. 하드웨어 조건은 `config/hardware-profiles.json`에 있습니다.

프로세스는 서로 분리됩니다.

| 명령 | 역할 |
| --- | --- |
| `python -m personal_env service dashboard` | 설정 대시보드 `127.0.0.1:8787` |
| `python -m personal_env service discord` | Discord 출력 |
| `python -m personal_env service pc` | PC 기능 API |
| `python -m personal_env service desktop` | 데스크톱 API |
| `python -m personal_env service whisper` | 전사 |
| `docker compose -f docker/searxng/docker-compose.yml up -d` | 검색 인덱스 |
| `ollama launch openclaw --model <openclaw 모델> --yes` | OpenClaw |
