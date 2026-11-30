# OpenClaw

OpenClaw는 PC 조작과 예약 도구의 기본 경로입니다. Ollama 0.18.1 이상에서 다음으로 설치합니다.

```text
ollama launch openclaw --model llama3.1:8b --yes
```

모델 자리는 프로필의 `models.openclaw`입니다. 워크스테이션, 균형, 소형은 `llama3.1:8b`입니다. 경량은 `llama3.2:3b`입니다. 둘 다 128k 문맥이라 OpenClaw의 64k 권장에 맞습니다. `qwen2.5:32b`는 문맥이 32k라 OpenClaw 기본 모델로 쓰지 않습니다.

설치가 끝나면 게이트웨이가 배경에서 동작합니다. 채널 연결은 별도입니다.

```text
openclaw configure --section channels
openclaw configure --section web
openclaw gateway stop
```

웹 검색은 `ollama signin`이 필요합니다. Discord HomeAgent와 OpenClaw에 같은 봇 토큰을 동시에 넣지 않습니다. PC 조작 채널은 OpenClaw에, 대화와 검색과 코드는 HomeAgent에 둡니다.

이 저장소의 Discord PC 분기는 셸을 OpenClaw에 넘기지 않습니다. 로컬 기능이 필요하면 승인 코드를 사용합니다.
