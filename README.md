# 블로그 콘텐츠 생성 API

## 실행 (Python 3.8 이상, 추가 설치 없음)
    python server.py
브라우저에서 http://127.0.0.1:8000 접속

## 환경변수 (선택)
| 이름 | 없을 때 |
|---|---|
| ANTHROPIC_API_KEY | 글 뼈대(템플릿)만 생성 |
| ANTHROPIC_MODEL | claude-sonnet-5-5 사용 |
| NCP_APIGW_API_KEY_ID, NCP_APIGW_API_KEY | 창작 예시 표시 (NAVER API HUB 키) |

설정 예: macOS/Linux `export ANTHROPIC_API_KEY=키` , Windows PowerShell `$env:ANTHROPIC_API_KEY="키"`

## API
| 메서드 | 경로 | 입력 |
|---|---|---|
| GET | /api/examples?q=검색어 | - |
| POST | /api/recommend | {"topic":"", "memo":""} |
| POST | /api/generate | {"topic":"", "memo":"", "style_id":"info"} |

style_id: info, review, compare, list, story

## 참고
- 네이버 결과는 검색 API의 정확도순이며 실제 검색 화면의 노출 순위와 다를 수 있음
- 스타일 추천은 키워드 일치 방식
- 내 컴퓨터용(127.0.0.1). 외부에 배포하려면 인증과 호출 제한을 추가해야 함

## GitHub Codespaces에서 실행 (내 컴퓨터에 설치 없이)
1. 저장소 화면에서 Code → Codespaces → Create codespace on main
2. 아래 터미널에 `python server.py` 입력
3. PORTS 탭에서 8000 포트의 주소를 열기 (공개 범위는 Private 유지)

API 키는 코드나 파일에 적지 말고 GitHub Settings → Codespaces → Secrets에 등록
(이름: ANTHROPIC_API_KEY 등, 이 저장소에 접근 허용). 등록 후 codespace를 다시 시작

GitHub Pages는 파이썬 서버를 실행하지 못하므로 이 앱에는 사용할 수 없음
