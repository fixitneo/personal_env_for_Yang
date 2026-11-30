# 하드웨어 프로필

| 프로필 | 조건 | Ollama | Whisper |
| --- | --- | --- | --- |
| workstation | NVIDIA, VRAM 16GB, RAM 48GB, 여유 40GB | qwen2.5:32b, phi4, llama3.1:8b, nomic-embed-text | large-v3 cuda float16 |
| balanced | RAM 32GB, 여유 22GB | qwen2.5:14b, qwen2.5-coder:7b, llama3.1:8b, nomic-embed-text | medium, GPU면 CUDA |
| compact | RAM 16GB, 여유 14GB | llama3.1:8b, qwen2.5:7b, nomic-embed-text | small int8 |
| light | RAM 8GB, 여유 5GB | llama3.2:3b, nomic-embed-text | base cpu int8 |

강제 지정:

```text
powershell -ExecutionPolicy Bypass -File .\installer\setup.ps1 -Profile compact
```

조건에 맞지 않으면 이유를 출력하고 더 낮은 프로필을 기록합니다. 디스크 여유는 모델 가중치가 들어가는 드라이브 기준입니다.

워크스테이션의 32B는 16GB GPU에서 시스템 메모리 오프로드를 전제로 합니다. RAM이 48GB 미만이면 균형 프로필을 사용합니다.
