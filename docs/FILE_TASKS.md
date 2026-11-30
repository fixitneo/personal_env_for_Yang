# 파일 작업

루트 기본값은 `%USERPROFILE%\PersonalEnv`입니다. `PERSONAL_ENV_ROOT`로 바꿉니다.

```text
00_Inbox
01_Work/documents
01_Work/code
02_Vault/images
02_Vault/media
02_Vault/notes
03_Archive
90_Installers
reports
```

```text
python -m personal_env file init
python -m personal_env file sort
python -m personal_env file sort --apply
python -m personal_env file catalog
```

확장자 규칙이 있으면 모델을 호출하지 않습니다. 없는 파일만 파일 모델이 폴더 이름을 고릅니다. 반환값이 허용 목록에 없으면 Inbox에 남습니다. 적용 시 같은 이름이 있으면 시각을 붙여 덮어쓰지 않습니다.

문서 색인은 설정된 루트의 md, mdx, txt만 모읍니다. 원본은 이동하지 않습니다.
