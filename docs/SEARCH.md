# 검색

검색은 출처가 있는 답만 성공입니다.

1. `SEARCH_BACKEND=auto`이면 Vane `/api/providers`가 200일 때 `/api/search`를 호출합니다.
2. Vane 응답에 본문과 http 출처가 모두 있어야 채택합니다.
3. 아니면 SearXNG `/search?format=json`을 사용합니다.
4. 검색 모델은 주어진 출처만 인용합니다. 파사드가 출처 목록을 답변 끝에 붙입니다.
5. 출처가 없으면 모델 답변을 만들지 않습니다.

모드:

| 모드 | 결과 수 | 모델 역할 |
| --- | --- | --- |
| speed | 3 | chat |
| balanced | 5 | search |
| quality | 8 | command |

Vane이 이미 `127.0.0.1:3000`에서 동작하면 추가 설치 없이 사용합니다. 없으면 Docker SearXNG만으로 같은 출력 형식을 유지합니다.
