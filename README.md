# MATEAT — Hi, Mate! 레시피 에이전트

네이버 메이트 블로그 레시피 **5,624개**를 구조화한 DB를 바탕으로, 내 재료와 상황에 맞는 레시피를 추천하고 조리 과정까지 돕는 대화형 요리 에이전트입니다.

- 배포 주소: https://mateat-chatbot.ai.hy.miwork.ai (VibeHub 비공개 앱)
- 실행 환경: Python 3.10 이상, 표준 라이브러리만 사용 (서버에 추가 패키지 없음)

## 주요 기능

| 기능 | 설명 |
| --- | --- |
| 대화형 추천 (AEO) | 메뉴명, 넣을·뺄 재료, 조리 시간, 조리 도구 조건으로 레시피를 찾고 이유와 함께 추천합니다. |
| My Fridge | 가상 냉장고에 재료를 아이콘으로 등록합니다. 켜면 보유 재료 충족률 순으로 추천하고 부족한 재료를 알려 줍니다. |
| 대체재 안내 | 원문에 적힌 대체재를 먼저 안내하고, 없으면 조리 용도에 맞는 냉장고 재료나 그 재료 없이 만드는 다른 레시피를 제안합니다. |
| 단계별 조리 | 원문 순서 그대로 한 단계씩 조리 카드로 보여 줍니다. 인분에 맞춰 재료량을 다시 계산합니다. |
| 보이스 메이트 | 현재 단계를 읽어 주고 "다음 단계", "5분 타이머"처럼 음성으로 조작하거나 질문할 수 있습니다. |
| 개인화 | 요리 경험, 식단, 알레르기, 좋아하는 음식과 싫어하는 재료를 추천에 반영합니다. 알레르기·식단은 서버가 검색 단계에서 직접 거릅니다. |
| 레시피북·기록 | 로그인하면 냉장고, 선호, 대화, 찜·조리 기록이 계정별로 저장됩니다. 요리 후 쓴 만큼 냉장고에서 뺍니다. |
| 출처 표시 | 모든 추천에 원문 작성자, 제목, 링크를 함께 보여 줍니다. |
| 한국어·영어 | 화면은 두 언어를 지원하고, 레시피 내용과 대화는 번역해서 보여 줍니다. |

## 시스템 구조

```
웹 화면 (mateat/assets)
   │  /api/chat 등
   ▼
Python 서버 (mateat/server.py)
   │
   ├─ LLM 에이전트 (mateat/agent.py) ── OpenAI 호환 API, 도구 호출
   │     └─ 도구 7개 (mateat/tools.py) ──▶ 검색·냉장고·대체재 로직
   ▼
Supabase PostgreSQL (mateat_mock 스키마, 읽기 전용 키 + 사용자 토큰)
```

질문이 들어오면 에이전트가 사용자 프로필, My Fridge 설정, 대화 문맥(직전 후보, 제외한 재료, 조리 중인 레시피와 단계)을 프롬프트에 넣고, 필요한 도구를 골라 호출합니다. 도구 결과를 보고 다시 판단하는 과정을 최대 4번 반복한 뒤, 도구가 조회한 자료에만 근거해 답합니다.

| 도구 | 역할 |
| --- | --- |
| `search_recipes` | 조건으로 레시피 검색 |
| `find_recipes_by_fridge` | 냉장고 재료로 만들 수 있는 레시피 검색 |
| `compare_recipe_to_fridge` | 레시피 필요량과 냉장고 재고 비교 |
| `lookup_substitution` | 재료 대체·생략 안내 |
| `get_recipe_details` | 재료·단계·시간·도구 조회, 레시피 비교 |
| `list_fridge_items` | 냉장고 재고 조회 |
| `propose_fridge_changes` | 냉장고 추가·수정·삭제 제안 (사용자가 확인해야 반영) |

재료와 조리 단계는 모델이 다시 쓰지 않고 DB에 저장된 원문 순서로 조리 카드에 보여 줍니다. 원문에 없는 분량, 시간, 대체 비율은 추측하지 않습니다.

## 폴더 구성

| 경로 | 내용 |
| --- | --- |
| `app.py` | 배포용 진입점. `0.0.0.0:$PORT`(기본 3000)로 서버를 엽니다. |
| `mateat/` | 에이전트, 도구, 검색(`catalog.py`), 냉장고, 식단, 계정·대화 저장, 번역, 음성 중계, HTTP 서버 |
| `mateat/assets/` | 화면(`index.html`, `app.css`, `app.js`, `i18n.js`)과 카탈로그 규칙 |
| `supabase/` | DB 스키마와 기능별 SQL |
| `extract_recipe.py`, `naver_blog.py` | 블로그 글 수집과 LLM 레시피 추출, seed SQL 생성 |
| `share/` | 팀원용 레시피 제출 페이지 원본과 빌드 스크립트 |
| `tests/` | 단위 테스트 |
| `screen-review/` | 화면 검토용 정적 페이지 |
| `others/` | 이전 버전 챗봇(규칙 기반 RAG 흐름, CLI). 현재 앱에서는 쓰지 않습니다. |

## 로컬 실행

같은 PowerShell 창에서 환경 변수를 설정한 뒤 실행합니다. 키는 저장소에 적지 마세요.

```powershell
$env:SUPABASE_URL = "https://<프로젝트>.supabase.co"
$env:SUPABASE_KEY = "<publishable 또는 anon 키>"
$env:ANSWER_API_BASE_URL = "https://api.openai.com/v1"
$env:ANSWER_API_KEY = "<API 키>"
$env:ANSWER_API_MODEL = "<도구 호출을 지원하는 모델 ID>"
```

```powershell
python app.py
```

브라우저에서 http://127.0.0.1:3000 을 엽니다. 포트는 `PORT`로 바꿀 수 있습니다.

| 변수 | 설명 |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_KEY` | Supabase 주소와 읽기 전용 publishable(또는 anon) 키. `service_role`·secret 키는 쓰지 않습니다. |
| `ANSWER_API_BASE_URL`, `ANSWER_API_KEY`, `ANSWER_API_MODEL` | OpenAI 호환 LLM API. 모델은 도구 호출을 지원해야 합니다. |
| `MINIAPP_LLM_BASE_URL`, `MINIAPP_LLM_API_KEY` | (VibeHub) 있으면 위 주소·키 대신 사용합니다. |
| `GROQ_API_KEY`, `GOOGLE_TTS_API_KEY` | (선택) 보이스 메이트 음성. 있으면 서버가 음성 인식(Groq Whisper)과 음성 합성(Google TTS)을 대신 처리해 아이폰에서도 손 없이 쓸 수 있습니다. 없으면 브라우저 음성 기능을 씁니다. |

보이스 메이트의 마이크는 VibeHub 포털 안에서는 막히므로 앱 주소로 직접 열어야 합니다.

## Supabase 준비 (처음 한 번)

1. SQL Editor에서 `supabase/mateat_mock_db.sql`(스키마)과 `supabase/setup_read_access.sql`(읽기 전용 권한)을 실행합니다.
2. Project Settings → Data API의 **Exposed schemas**에 `mateat_mock`을 추가합니다. 없으면 조회가 HTTP 406으로 실패합니다.
3. 기능별 SQL을 실행합니다. 모두 다시 실행해도 안전합니다.
   - `user_fridge.sql`: 계정, 냉장고, 레시피북
   - `chat_history.sql`: 계정별 대화 기록
   - `ingredient_tags.sql`: 알레르기·식단 판단용 재료 분류
   - `home_recommendation_recipes.sql`, `recipe_browse_categories.sql`, `recipe_time_display.sql`, `recipe_english_titles.sql`, `recipe_favorites.sql`, `recipe_blogger_citations.sql`: 홈·탐색 목록, 시간 표시, 영어 제목, 찜, 출처 표시
4. Authentication → Email에서 **Confirm email**을 끕니다. 아이디는 내부적으로 가짜 이메일로 가입하므로, 켜 두면 가입이 끝나지 않습니다.

## 레시피 추가

DB에는 관리자만 씁니다. 앱과 추출 도구는 읽기 전용 키만 사용합니다.

```
블로그 글 → LLM 추출(JSON 초안) → 형식 검사·검토 → ID 부여 후 SQL 생성 → SQL Editor에서 실행
```

- **팀원:** 레시피 제출 페이지(`share/`)에 블로그 글을 붙여 넣으면 JSON 초안이 만들어집니다. 검토 후 JSON(또는 SQL)을 관리자에게 보냅니다.
- **관리자:** 받은 JSON을 `raw/`에 모아 한 번에 SQL로 만듭니다. 이미 등록된 글은 거부하고, DB의 다음 번호(`P###`, `R###`)를 붙입니다.

```powershell
python extract_recipe.py --sql raw\a.json raw\b.json --out raw\batch.sql
```

- **직접 추출:** 네이버 블로그 URL만으로 글을 가져와 초안을 만들 수 있습니다. 이때만 `requests`, `beautifulsoup4`, `protego`가 필요합니다.

```powershell
python extract_recipe.py --url "https://blog.naver.com/아이디/글번호" --mate
```

추출 프롬프트는 원문에 없는 값을 비워 두고, "익을 때까지"처럼 모호한 조리 설명은 불 세기·시간·눈으로 확인할 신호로 바꿔 씁니다. 원문에 없는 기준을 일반 상식으로 보충한 경우에는 `quality_flags`에 기록합니다. `raw/`는 저장소에 올라가지 않습니다.

## 배포

VibeHub 저장소의 `main`에 푸시하면 GitLab CI가 이미지를 빌드하고 배포합니다(`Dockerfile`, `.gitlab-ci.yml`, `app-manifest.yaml`, 상태 확인 주소 `/healthz`).

| 원격 | 주소 | 용도 |
| --- | --- | --- |
| `origin` | GitHub `WIITYTILY0529/MATEAT` | 코드 보관 |
| `vibehub` | `git.vh.miwork.ai/ai-hy/mateat-chatbot` | 배포 |

환경 변수는 VibeHub 앱 관리 → 환경변수에 등록합니다. 컨테이너 메모리 한도는 512MB이며, 서버는 1분마다 메모리 사용량을 로그에 남깁니다.

## 테스트

```powershell
python -m unittest discover -s tests
```

## DB 구조 (`mateat_mock`)

| 테이블 | 내용 |
| --- | --- |
| `source_posts` | 원문 글: URL, 작성자, 작성 시각, 공감·댓글 수 |
| `recipes` | 레시피 기본 정보와 추출 원본 전체(`original_record`) |
| `ingredients`, `recipe_ingredients` | 표준 재료명, 레시피별 재료·분량·역할 |
| `recipe_steps`, `recipe_tools` | 조리 단계(순서·시간·온도·불 세기), 조리 도구 |
| `substitutions` | 원문에 적힌 대체 재료와 근거 |
| `home_recommendation_recipes` | 홈·검색 목록용 요약 (`recipes`가 바뀌면 트리거로 갱신) |
| `user_profiles`, `user_fridge_items`, `user_recipes`, 대화 테이블 | 계정별 프로필, 냉장고, 레시피북, 대화 (RLS로 본인 행만 접근) |
