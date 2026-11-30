# Discord 출력

봇은 메시지 내용 인텐트가 켜진 Discord 애플리케이션 토큰으로 동작합니다.

1. 작성자가 `DISCORD_ALLOWED_USER_IDS`에 있는지 확인합니다.
2. `!` 명령은 `!explain`, `!status`, `!search`, `!approve`입니다.
3. 채널 ID가 비어 있으면 허용된 사용자의 일반 메시지만 처리합니다.
4. 채널 ID가 있으면 역할에 따라 일반, 명령, 작업, 검색으로 나눕니다. logs 채널의 수신 메시지는 무시합니다.
5. 답변은 1800자 단위로 나누고 로컬 기억에 남깁니다.
6. 온라인 전환 때 notify 또는 general 채널에 한 줄 상태를 보냅니다.
7. Whisper와 PC API는 `DISCORD_WEBHOOK_LOGS`가 있을 때 요약만 보냅니다.

채널을 자동으로 만들려면 봇에 채널 관리 권한을 주고 `DISCORD_GUILD_ID`를 채운 뒤 `python -m personal_env service discord-init`을 실행합니다.
