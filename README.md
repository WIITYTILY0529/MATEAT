# Hi, Mate! 레시피 챗봇

팀 공용 **Supabase DB(`mateat_mock` 스키마, recipes v3 형식)** 를 근거로 요리 질문에 답하는 챗봇입니다.

- **외부 API(OpenAI 호환):** 질문 분석과 자연어 답변을 맡습니다.
- **Python:** Supabase에서 레시피를 검색하고 제외 재료를 걸러 냅니다.
- **실행 방식:** 웹 화면과 터미널(CLI) 두 가지입니다.

## MATEat 에이전트 화면

이 브랜치의 웹 진입점은 `python app.py`입니다. 기본 포트는 `3000`이며
`PORT`로 변경할 수 있습니다. 팀 환경의 `SUPABASE_URL`, `SUPABASE_KEY`,
`ANSWER_API_BASE_URL`, `ANSWER_API_KEY`, `ANSWER_API_MODEL`을 설정하세요.
모델은 OpenAI 호환 도구 호출을 지원해야 합니다. Python 표준 라이브러리로 실행합니다.

웹 화면은 Supabase의 `mateat_mock.recipes.original_record`에서 레시피를 읽고,
선택한 레시피와 냉장고 재고를 에이전트 도구에 전달합니다. 로그인하지 않으면 예시 냉장고를
브라우저 세션별 서버 메모리에만 둡니다.

부족한 재료 이름에는 네이버 쇼핑 검색 링크를 붙입니다. 링크는 모델이 아니라 화면이 서버가 계산한 `missing` 목록으로 만듭니다(`app.js`의 `shopUrl`).

레시피는 항상 조리 카드로 보여 줍니다. 카드는 모델이 아니라 DB 레시피로 만들고(`agent.py`의 `recipe_cards`), 모델이 조리법을 글로만 답하면 `get_recipe_details` 호출을 강제합니다.

화면은 `MATEAT_Prototype_Stage_final.html`의 19개 화면(홈·추천·대화·조리·보이스 메이트·완료, 냉장고·꾸미기·레시피북,
프로필·설정·기록)을 따릅니다. 음식 그림은 분류와 재료 이름으로 고른 이모지이고, 난이도는 원문에 있을 때만 보입니다.
보이스 메이트는 브라우저 내장 한국어 음성을 씁니다. 입력창과 보이스 메이트의 🎤 버튼은 브라우저 음성 인식(Chrome·Edge·Safari)으로 말을 받아 바로 보내고, 보이스 메이트에서 '다음 단계', '이전 단계', '다시 들려줘', '멈춰', '계속'은 바로 실행하며 그 밖의 말은 조리 질문으로 답을 읽어 줍니다. 보이스 메이트의 **불러서 말하기**를 켜면 손을 쓰지 않고 "메이트잇아, 다음 단계"처럼 불러서 명령할 수 있습니다(재료 알려줘, 몇 단계야, 처음부터, 요리 끝났어, 그만 들어 포함). 답을 읽은 뒤 10초 동안은 호출어 없이 이어서 말할 수 있습니다(대화 모드). 켜 둔 동안 브라우저 음성 인식을 계속 쓰고(Chrome은 소리를 Google로 전송), 안내 음성을 읽는 동안에는 듣지 않으며, 화면이 꺼지지 않게 합니다. 보이스 메이트를 떠나거나 다른 탭으로 가면 꺼집니다. VibeHub 포털 안에서는 마이크가 막히므로 앱 주소로 직접 열어야 합니다. 검색 기록은 이 브라우저에만 계정별로 저장합니다.

### 알레르기·식단

`supabase/ingredient_tags.sql`의 재료 분류표로 판단합니다(`mateat/diet.py`). 저장된 알레르기는 채팅 검색의 재료 제외 조건에 자동으로 추가됩니다.
추천에서는 등록한 알레르기 성분이 들어 있거나 들어 있을 수 있는 레시피를 제외합니다. 분류된 알레르기 항목을 설정했다면 재료 분류를 확인할 수 없는 레시피도 제외합니다.
사용자가 특정 메뉴의 조리법을 직접 요청하면 성분 경고와 함께 원문을 볼 수 있습니다. 조리 전에 제품 성분표와 원문을 확인해야 합니다.
새 레시피를 넣은 뒤에는 `SELECT * FROM mateat_mock.ingredient_tags_missing;`으로 분류가 없는 재료를 확인해 채웁니다.

### 계정과 냉장고 DB

로그인하면 냉장고, 좋아하는 음식, 싫어하는 재료가 Supabase에 사용자별로 저장되고 다른 기기와
서버 재시작 뒤에도 유지됩니다. 조리를 마치고 다 쓴 재료를 고르면 DB에서도 삭제됩니다.
선호는 챗봇이 메뉴를 추천할 때 참고합니다. 대화 기록은 저장하지 않습니다.

요리 유형(한식·양식·중식·일식·기타) 선호도 1~5점은 검색 결과와 냉장고 추천의 순서에 반영합니다(`mateat/preferences.py`). 로그인하지 않으면 세션에만 남고, 로그인하면 DB에 저장합니다.

레시피북(`mateat_mock.user_recipes`)은 로그인한 사용자만 씁니다. 요리를 마칠 때 쓴 재료의 양을 적으면 그만큼 냉장고에서 빼고(0이 되면 삭제), 횟수를 세고 저장·별점·메모를 남기며, 같은 레시피를 3번째 마치면 즐겨찾기에 추가할지 한 번만 묻습니다. 요리 유형 점수가 같으면 즐겨찾기를 먼저 추천합니다. `cook_complete` 함수가 필요하므로 `supabase/user_fridge.sql`을 먼저 실행한 뒤 앱을 배포합니다.

- **계정:** Supabase Auth가 아이디·비밀번호를 관리합니다(비밀번호는 앱 테이블에 저장하지 않습니다).
  아이디는 내부적으로 `아이디@users.mateat.app` 이메일로 등록하므로 이메일로 비밀번호를 찾을 수 없습니다.
- **테이블:** `mateat_mock.user_profiles`(아이디·선호·냉장고 버전), `mateat_mock.user_fridge_items`(재료·수량·단위).
  RLS로 로그인한 본인 행만 읽고 쓰며, 앱은 기존 publishable 키와 사용자 토큰만 씁니다.
- **변경 충돌:** 냉장고 변경은 `fridge_apply` 함수가 버전을 확인한 뒤 한 번에 반영합니다. 다른 화면에서 먼저
  바꿨으면 409로 거절하고 목록을 다시 불러오게 합니다.
- **쿠키:** HTTPS에서는 VibeHub 포털의 iframe 안에서도 유지되도록 `SameSite=None; Secure; Partitioned`를 씁니다.
  로그인 유지 쿠키(refresh 토큰, 30일)로 서버가 재시작돼도 다시 로그인합니다.

처음 한 번 설정합니다.

1. Supabase SQL Editor에서 `supabase/user_fridge.sql`을 실행합니다(다시 실행해도 안전합니다).
2. Supabase **Authentication → Sign In / Providers → Email**에서 **Confirm email**을 끕니다.
   켜 두면 가짜 이메일로 확인 메일을 보내려 해서 가입이 끝나지 않습니다.
3. 새 환경 변수는 없습니다.

참고: Supabase Auth의 요청 한도는 IP 기준이라 모든 로그인이 서버 한 곳에서 나가는 이 구조에서는
가입·로그인이 몰리면 잠시 429로 막힐 수 있습니다.

`mateat/`에는 에이전트와 도구, 냉장고·세션, HTTP 서버, 모델 API와 Supabase 연동 코드가 있습니다.
화면은 한국어와 영어를 지원합니다. `app.js`는 한국어로만 그리고, 영어일 때 `i18n.js`가 화면의 글을 바꿉니다. **화면 문구나 서버 오류 문구를 새로 넣으면 `i18n.js`의 `UI`(이름·숫자가 들어가면 `RULES`)에 영어를 추가하세요.** 레시피 내용과 채팅은 `translate.py`가 답변 모델로 번역하며(서버 메모리에 보관), 검색·추천·알레르기 판단은 항상 한국어로 합니다.

화면(`index.html`, `app.css`, `app.js`)과 카탈로그 규칙은 `mateat/assets/`에 있습니다. 로컬에서는
`start_mateat.command`로 시작할 수 있습니다.

아래 설명은 기존 `others/server.py`와 CLI 경로에 해당합니다.

## 1. 처리 흐름

```
질문 ──▶ ① 외부 API: 질문 분석 ──▶ ② Supabase 조회 + 제외 재료 필터 ──▶ ③ 답변
          (요리명·의도·제외 재료 JSON)    (REST API, 읽기 전용)             │
                                                          ┌──────────┴──────────┐
                                                 전체 조리법(steps)       분량·시간·대체 재료 등(text)
                                                 저장된 단계를 그대로       외부 API가 검색된
                                                 번호 붙여 출력            레시피만 근거로 답변
```

1. **질문 분석:** 외부 API가 질문에서 요리명, 의도, 제외 재료, 답변 유형, 조건 변경 방식을 JSON으로 뽑습니다. 이때 요리명·별칭 목록과 재료 목록을 Supabase에서 가져와 함께 보냅니다.
2. **검색과 필터:** Python이 요리명이나 별칭(`aliases`)이 같은 레시피를 찾습니다. 같은 것이 없으면 이름에 검색어가 들어간 레시피를 찾습니다(예: "김치찌개" → "류수영 돼지고기 김치찌개"). 재료의 원문명이나 표준명(`normalized_name`)이 제외 재료와 같은 후보는 뺍니다.
3. **후보 선택:** 후보가 여러 개면 웹에서 사용자가 하나를 고릅니다. 이후 질문은 고른 레시피로만 답합니다.
4. **답변:** 전체 조리법 요청이면 저장된 `steps`를 `order` 순서대로 출력합니다(API 호출 없음). 그 밖의 질문은 검색된 v3 레코드 전체를 근거로 외부 API가 답합니다. 레코드에는 분량, 대체 재료, 팁 등이 들어 있습니다.

## 2. 파일 구성

| 파일 | 역할 |
| --- | --- |
| `others/server.py` | 웹 화면과 HTTP API(`/api/status`, `/api/chat`, `/api/select`, `/api/reset`)를 제공합니다. 127.0.0.1에서만 열립니다. |
| `others/chat_service.py` | 웹 세션별 대화 상태, 후보 선택, 분석 → 검색 → 답변 순서를 관리합니다. 시작할 때 환경 변수 설정 여부를 확인합니다. |
| `others/chatbot.py` | 같은 흐름을 터미널에서 단계별로 출력하며 실행합니다. |
| `mateat/recipe_store.py` | Supabase REST API(`/rest/v1`, `Accept-Profile: mateat_mock`)로 레시피를 읽습니다. 요리명·별칭 검색과 제외 재료 검사를 담당합니다. |
| `mateat/answer_api.py` | OpenAI 호환 `POST {BASE_URL}/chat/completions`를 호출합니다(`chat_completion`). |
| `others/rag_flow.py` | 질문 분석 프롬프트와 JSON 검증, 제외 조건 계산, 답변 프롬프트, 조리 단계 출력을 담당합니다. |
| `extract_recipe.py` | 복사한 블로그 글에서 v3 레시피 초안을 추출하고, 확인한 초안으로 Supabase seed SQL을 만듭니다(7절). |
| `supabase/mateat_mock_db.sql` | 팀원이 만든 스키마(7개 테이블)와 실제 네이버 블로그 레시피 11건의 seed입니다. |
| `supabase/setup_read_access.sql` | 챗봇용 읽기 전용 권한(GRANT SELECT + RLS 조회 정책)을 설정합니다. |
| `supabase/recipe_v3_example.json` | v3 레코드 예시입니다. 추출 스크립트가 형식 기준으로 사용합니다. |
| `others/frontend/` | MATEat 프로토타입(19개 화면)을 구현한 모바일 앱입니다(`index.html`, `styles.css`, `app.js`, `logo.png`). 스플래시 → AEO 검색·추천(A1·A2) → 레시피 답변(A3) → 쇼케이스·단계별 조리·보이스 메이트·완료(A5~A8), 내 냉장고(B1~B6), 레시피북(B7), 프로필·기록(C1~C3). AEO는 서버 API를 쓰고, 냉장고·레시피북·프로필·기록은 브라우저 localStorage에 저장됩니다(기기마다 따로). |
| `others/local_llm.py` | 예전 로컬 Qwen3-8B 코드입니다. 현재 실행 경로에서는 쓰지 않습니다. |

`others/WEB_README.md`와 `docs/external-api/`는 예전 로컬 모델·SQLite 기준 문서입니다. 현재 구조는 이 README를 따르세요.

## 3. 설치

Python 3.10 이상이 필요합니다. 추가 패키지는 없습니다. `.venv`가 이미 있다면 이 단계는 건너뜁니다.

```powershell
python -m venv .venv
```

## 4. Supabase 준비 (팀에서 한 번)

1. **스키마와 데이터 만들기:** Supabase Dashboard → SQL Editor에서 `supabase/mateat_mock_db.sql`을 실행합니다. 이미 실행했다면 건너뜁니다. 다시 실행해도 기존 행은 유지됩니다.
2. **읽기 권한 주기:** 같은 SQL Editor에서 `supabase/setup_read_access.sql`을 실행합니다.
   - `anon`, `authenticated` 역할에 조회 권한과 RLS 조회 정책을 줍니다.
   - 쓰기 권한은 주지 않습니다. 그래서 공개 키로는 데이터를 바꿀 수 없습니다.
3. **스키마 노출:** Dashboard → Project Settings → Data API(API 설정)에서 **Exposed schemas**에 `mateat_mock`을 추가하고 저장합니다. 이 설정이 없으면 조회가 HTTP 406 등으로 실패합니다.
4. **주소와 키 확인:** Project Settings → API Keys에서 두 값을 확인합니다.
   - Project URL: `https://<프로젝트>.supabase.co`
   - **publishable 키(`sb_publishable_...`)** 또는 예전 형식의 **anon 키(`eyJ...`)**
   - `service_role`이나 secret 키는 쓰지 마세요.

## 5. 환경 변수 설정

서버나 CLI를 실행할 **같은 PowerShell 창**에서 다섯 개를 설정합니다. 창을 닫으면 사라지므로 새 창에서는 다시 설정합니다.

```powershell
$env:SUPABASE_URL = "https://<프로젝트>.supabase.co"
$env:SUPABASE_KEY = "<publishable 또는 anon 키>"
$env:ANSWER_API_BASE_URL = "https://api.openai.com/v1"
$env:ANSWER_API_KEY = "<API 키>"
$env:ANSWER_API_MODEL = "<제공업체의 모델 ID>"
```

| 변수 | 설명 |
| --- | --- |
| `SUPABASE_URL` | Supabase Project URL입니다. 끝의 `/rest/v1`은 코드가 붙입니다. |
| `SUPABASE_KEY` | 읽기 전용 publishable 키 또는 anon 키입니다. `eyJ`로 시작하는 예전 키는 `Authorization` 헤더에도 함께 보냅니다. |
| `ANSWER_API_BASE_URL` | `/chat/completions` 바로 앞까지의 주소입니다. 제공업체가 요구하면 `/v1` 같은 경로를 포함합니다. 예시는 OpenAI 주소이므로 다른 제공업체는 해당 문서의 OpenAI 호환 주소로 바꿉니다. |
| `ANSWER_API_KEY` | 제공업체에서 발급한 API 키입니다. |
| `ANSWER_API_MODEL` | 제공업체의 모델 ID입니다. 질문 분석, 답변 생성, 레시피 추출에 같은 모델을 씁니다. |
| `GROQ_API_KEY`, `GOOGLE_TTS_API_KEY` | (선택) 보이스 메이트 음성 키입니다. 둘 다 있으면 안내를 Google Cloud TTS(한국어 WaveNet)로 읽고, 불러서 말하기는 마이크 녹음을 `/api/stt`로 보내 Groq Whisper(`whisper-large-v3-turbo`)로 받아 적습니다. 아이폰에서 손 없이 쓰려면 필요합니다. 없으면 브라우저 음성 인식·음성을 씁니다. Secret 환경변수에 넣고 저장한 뒤 다시 배포해야 반영됩니다. |

- 키는 코드나 저장소 파일에 적지 마세요.
- **외부 API로 전송되는 데이터:**
  - 질문 분석: 질문, 최근 대화, 현재 조건, 선택한 레시피, 요리명·별칭 전체, 재료명 전체
  - 답변 생성: 질문, 최근 대화, 검색된 v3 레코드(출처와 작성자 포함)

## 6. 이전 챗봇 실행

### 웹

```powershell
.\.venv\Scripts\python.exe -m others.server
```

브라우저에서 http://127.0.0.1:8000 을 엽니다. 8000 포트가 이미 쓰이고 있으면 `--port 8001`을 붙이고 http://127.0.0.1:8001 을 엽니다. 종료는 터미널에서 Ctrl+C입니다.

- 상단에 "대화할 준비가 됐어요 · 레시피 N개"가 보이면 Supabase 조회까지 된 상태입니다. N은 Supabase의 레시피 수입니다.
- 설정이 없거나 Supabase 조회가 실패하면 "서버 설정이 필요해요"가 표시됩니다. 원인은 터미널이나 `/api/status`의 `error`에서 확인합니다.
- 답변 아래 "참고한 레시피 보기"를 펼치면 다음을 볼 수 있습니다: 시간·인분(없으면 "정보 없음"), 분량이 포함된 재료, 요약, 단계, 작성자와 **원문 보기** 링크.
- 대화는 브라우저 쿠키별로 서버 메모리에 보관됩니다. 새 대화 버튼을 누르거나 서버를 재시작하면 초기화됩니다.

### CLI

```powershell
.\.venv\Scripts\python.exe -m others.chatbot
```

`종료`, `exit`, `quit`으로 끝내고 `초기화`로 문맥을 지웁니다.

### 동작 확인 예 (seed 11건 기준)

| 질문 | 기대 동작 |
| --- | --- |
| 명란 비빔밥 만드는 법 알려줘 | R010의 저장 단계 5개를 분량이 포함된 재료와 함께 출력 |
| (이어서) 오이 대신 뭐 넣어도 돼? | `substitutions`를 근거로 아보카도, 단무지 등을 답변 |
| 김치찌개 몇 인분이야? | 이름에 "김치찌개"가 들어간 R002를 찾아 4인분이라고 답변 |
| 돼지고기 없는 김치찌개 알려줘 | R002가 돼지고기 때문에 제외되어, 조건에 맞는 레시피가 없다고 안내 |
| 간장 소불고기 조리 시간 알려줘 | R004의 20분을 답변 |
| 저당 레시피 알려줘 | R003A, R003B 두 후보를 보여 주고 선택을 요청 |

## 6-1. VibeHub 배포

앱은 VibeHub(https://ai.hy.miwork.ai)의 웹 앱 `mateat-chatbot`으로 배포합니다. 접속 주소는 https://mateat-chatbot.ai.hy.miwork.ai 이고, 비공개 앱입니다. 같은 저장소를 원격 두 곳에 푸시합니다.

| 원격 | 주소 | 용도 |
| --- | --- | --- |
| `origin` | GitHub `WIITYTILY0529/recipe-rag-chatbot` | 코드 보관 |
| `vibehub` | `git.vh.miwork.ai/ai-hy/mateat-chatbot` | `main`에 푸시하면 GitLab CI가 이미지를 빌드하고 배포 |

- **배포 설정 파일:** `Dockerfile`, `.gitlab-ci.yml`, `app-manifest.yaml`은 VibeHub Python 템플릿에서 가져왔습니다. 매니페스트 기준으로 진입점은 `app.py`, 포트는 3000, 상태 확인 주소는 `/healthz`입니다.
- **`app.py`:** MATEat 에이전트 서버를 `0.0.0.0:$PORT`로 실행합니다. 이전 웹 챗봇은 로컬에서 `python -m others.server`로 실행할 수 있습니다.
- **환경 변수:** 키는 저장소에 넣지 않습니다. VibeHub 앱 관리 → **환경변수**에서 다섯 개를 등록합니다: `SUPABASE_URL`, `SUPABASE_KEY`, `ANSWER_API_BASE_URL`, `ANSWER_API_KEY`, `ANSWER_API_MODEL`.
- **배포 명령:** 아래 두 명령을 차례로 실행합니다. VibeHub 인증에는 개인 Git PAT를 씁니다.

```powershell
git push origin main
```

```powershell
git push vibehub main
```

- **접근:** 앱 코드에는 로그인 검사가 없지만, 비공개 앱은 VibeHub 앞단에서 로그인하지 않은 요청을 401로 막습니다(2026-11-26 확인). 질문마다 팀 API 예산이 차감됩니다.

## 7. 레시피 추가 (네이버 메이트 글 등)

DB(Supabase)는 **관리자 두 명만** 직접 다룹니다. 팀원은 레시피를 추출해 **JSON 파일**로 관리자에게 보내고, 관리자가 모아서 SQL로 반영합니다. 챗봇 앱과 추출 도구는 DB에 쓰지 않습니다.

```
팀원: 블로그 글 txt → 공유 링크(레시피 제출 페이지)에서 Claude로 추출·검토 → JSON 저장 → 관리자에게 전달
관리자: JSON 여러 개 → extract_recipe.py --sql (ID 자동 부여) → SQL Editor에서 실행 → 챗봇에 바로 반영
```

### 7-1. 팀원: 레시피 제출

1. **원문 저장:** 블로그 본문 전체(재료, 조리 과정, 팁, 협찬 표기)를 복사해 메모장에 붙여 넣고 `.txt`로 저장합니다.
2. **제출 페이지 열기:** 관리자가 공유한 "MATEat 레시피 제출" 링크(Claude Artifact, https://claude.ai/artifact/C1tXxtLAoGKVK6NJxhaA4k)를 claude.ai에 로그인한 상태로 엽니다. 챗봇 앱과는 별개 페이지라 VibeHub 권한이 필요 없습니다.
3. **붙여넣기:** 네이버 블로그 글 화면에서 Ctrl+A → Ctrl+C 한 뒤 페이지의 입력칸에 붙여 넣으면 바로 자동 추출이 시작됩니다(30초~2분). txt 파일로 올려도 됩니다.
   - 붙여 넣은 내용에서 원문 URL, 작성일, 공감·댓글 수, 네이버 메이트 표시, 본문 이미지 주소를 브라우저 안에서 먼저 찾고, Claude가 작성자 닉네임과 빠진 값을 채웁니다. 값은 "글 정보"에서 고칠 수 있고 JSON에 바로 반영됩니다. 이미지 주소는 `source.images`에 들어갑니다.
   - URL이 붙여 넣은 내용에 없으면 주소창의 글 주소를 URL 칸에 넣어 주세요.
   - 처음 한 번은 이 페이지가 Claude를 쓰도록 허용하는 창이 뜹니다. 추출에는 **페이지를 연 사람의 Claude 사용량**이 쓰입니다.
   - 페이지가 네이버에 직접 접속하지는 않습니다. 네이버 블로그 robots.txt가 AI·RAG 목적의 자동 수집을 금지하므로, 사람이 글을 보고 복사하는 방식만 씁니다.
   - 페이지에 들어 있는 기준 목록으로 이미 DB에 있는 글인지 바로 알려 줍니다. 목록은 페이지를 게시한 날짜 기준이라, 최종 중복 검사는 관리자 단계에서 다시 합니다.
   - 한 글에 요리가 여러 개면 레시피가 나눠져 나옵니다.
4. **검토:** 요약 카드와 원문을 비교합니다. 고칠 내용은 **레시피 JSON** 칸에서 직접 수정하고 **다시 검사**를 누릅니다.
   - 요리명과 짧은 별칭(`aliases`, 예: "김치찌개")
   - 재료와 분량(`amount_raw`), 표준 재료명(`normalized_name`, "DB에 없는 재료명" 안내 참고)
   - 단계 순서와 내용, 원문에 없는 시간·인분은 `null`
   - 대체 재료(`substitutions`), 협찬 여부(`commercial_context`)
5. **전달:** 형식 검사를 통과하면 **JSON 파일 저장**이 켜집니다. 파일(`recipe_아이디_글번호.json`)을 관리자에게 보냅니다. 저장이 안 되면 **JSON 복사**로 내용을 보냅니다.

ID(`P###`/`R###`)는 비어 있는 것이 정상입니다. 관리자가 반영할 때 붙입니다.

**SQL로 바로 내보내기:** 검사를 통과하면 **SQL 파일 저장**과 **SQL 복사**도 켜집니다.
- 내보낸 SQL에는 `mateat_mock` 스키마와 7개 테이블 정의(`IF NOT EXISTS`), RLS와 읽기 전용 정책(`setup_read_access.sql`과 같은 내용), INSERT 문이 들어 있습니다. Supabase SQL Editor에서 그대로 실행하면 됩니다.
- `post_id`/`recipe_id`는 **실행하는 순간** DB의 다음 번호로 붙습니다. 그래서 여러 사람이 따로 내보내도 번호가 겹치지 않습니다.
- 같은 URL의 글이 이미 있으면 "이미 등록된 글입니다" 오류를 내고 아무것도 넣지 않습니다. 전체가 트랜잭션 하나로 묶여 있습니다.
- Claude 페이지는 `.sql` 확장자로 직접 저장할 수 없어서 `recipe_아이디_글번호.sql.zip`으로 저장됩니다. 압축을 풀면 `.sql` 파일이 나옵니다.
- 임시 테이블이나 UPDATE 없이 블록 하나(`DO`) 안에서 번호를 붙이고 넣기 때문에, Supabase SQL Editor의 "WHERE 없는 UPDATE"·"RLS 없는 테이블" 경고가 뜨지 않습니다.

**제출 페이지 관리(관리자):** 페이지 원본은 `share/recipe_submit.template.html`입니다. DB에 레시피를 반영한 뒤 `share/build_submit_page.py`를 실행하면 최신 재료명·등록된 글 목록이 들어간 `share/recipe_submit.html`이 만들어집니다. 이 파일을 같은 Artifact 주소로 다시 게시합니다. 팀원이 페이지를 열려면 Artifact의 Share 메뉴에서 공유해야 합니다.

### 7-2. 관리자: DB 반영

1. 받은 JSON 파일을 `raw/` 폴더에 모읍니다(`raw/`는 GitHub에 올라가지 않습니다).
2. 5절의 Supabase 환경 변수를 설정한 창에서 한 번에 SQL을 만듭니다.

   ```powershell
   .\.venv\Scripts\python.exe extract_recipe.py --sql raw\recipe_a_111.json raw\recipe_b_222.json --out raw\batch_1126.sql
   ```

   - 모든 파일의 v3 형식을 다시 검사합니다.
   - 이미 DB에 있는 글, 같은 글을 두 사람이 보낸 경우를 거부합니다.
   - Supabase의 마지막 게시글 번호 다음부터 파일 순서대로 ID를 붙입니다(예: `P011`→`R011`, 한 글에 여러 개면 `R011A`, `R011B`).
3. Supabase Dashboard → SQL Editor에 SQL 파일 내용을 붙여 넣고 실행합니다. 마지막에 추가된 `recipe_id` 목록이 나오면 성공입니다. 챗봇에는 바로 반영됩니다.

SQL을 만든 뒤 실행하기 전에 다른 SQL을 먼저 실행하면 번호가 겹칠 수 있습니다. 관리자 두 명이 동시에 반영하지 않도록 순서를 정하세요. 겹친 SQL은 `ON CONFLICT DO NOTHING` 때문에 오류 없이 일부가 무시되므로, 실행 결과의 `recipe_id` 목록을 꼭 확인하세요.

### 7-3. 관리자가 직접 추출할 때 (CLI)

```powershell
.\.venv\Scripts\python.exe extract_recipe.py raw\글.txt --url "https://blog.naver.com/아이디/글번호" --author "작성자" --mate
```

웹 화면과 같은 초안을 `raw\글.json`으로 만듭니다. 선택 옵션은 `--likes N`, `--comments N`, `--published-date YYYY-MM-DD`, `--published-raw "원문 표시 시각"`, `--handle`입니다. 이후 7-2와 같이 `--sql`로 반영합니다.

네이버 블로그 글은 텍스트 파일 없이 URL만으로도 됩니다. `naver_blog.py`가 본문, 작성자, 작성 시각, 공감·댓글 수를 가져와 `raw\아이디_글번호.txt`로 저장한 뒤 같은 방식으로 추출합니다. 직접 준 옵션이 가져온 값보다 우선합니다.

```powershell
.\.venv\Scripts\python.exe -m pip install requests beautifulsoup4 protego
.\.venv\Scripts\python.exe extract_recipe.py --url "https://blog.naver.com/아이디/글번호" --mate
```

`naver_blog.py`는 robots.txt를 확인하고 요청 사이에 0.7초 이상 쉽니다. 공감·댓글 수가 정적 HTML에 없으면 Playwright(`pip install playwright`, `python -m playwright install chromium`)로 페이지를 렌더링해 읽고, Playwright가 없으면 비워 둡니다. 이 패키지들은 관리자 PC에서만 필요하고 챗봇 서버(`requirements.txt`)에는 넣지 않았습니다.

## 8. 오류와 대처

| 증상 | 원인과 대처 |
| --- | --- |
| "SUPABASE_URL, SUPABASE_KEY를 설정해 주세요" | 같은 창에서 환경 변수를 설정하고 다시 실행하세요. |
| "Supabase 조회가 실패했습니다 (HTTP 401)" + API key 관련 메시지 | 키가 틀렸습니다. publishable 키나 anon 키인지 확인하세요. |
| "… (HTTP 406)" 또는 schema 관련 메시지 | Exposed schemas에 `mateat_mock`이 없습니다(4절 3단계). |
| "… (HTTP 401/403)" + permission denied, 또는 HTTP 404 | `setup_read_access.sql`을 실행하지 않았거나 테이블이 없습니다(4절 1~2단계). |
| 레시피 수가 0 | RLS 조회 정책이 없으면 오류 없이 빈 결과가 나옵니다. `setup_read_access.sql`을 실행하세요. |
| "외부 API 요청이 실패했습니다 (HTTP 401/404/429)" | API 키, 주소의 `/v1`·모델 ID, 요청 한도를 확인하세요. |
| "검색 조건의 변경 방식을 파악하지 못했습니다" 등 | 분석 JSON이 형식에 맞지 않습니다. 다시 질문하거나 다른 모델을 쓰세요. |

웹에서는 API·Supabase 오류가 HTTP 502로, 분석 형식 오류가 422로 반환됩니다.

## 9. DB 구조 (`mateat_mock`)

| 테이블 | 내용 |
| --- | --- |
| `source_posts` | 게시글: `post_id`, 원문 URL, 작성자, 작성 시각, `is_naver_mate`, 공감·댓글 수 |
| `recipes` | 레시피: `recipe_id`, `post_id`, 요리명, 요약, 시간, 난이도, 인분 범위, v3 원본 전체(`original_record` jsonb) |
| `ingredients` | 표준 재료명(`canonical_name`) |
| `recipe_ingredients` | 레시피별 재료: 원문명, 표준명, 분량, 단위, 역할, 소속 묶음, 선택 여부 |
| `recipe_tools` | 조리 도구 |
| `recipe_steps` | 조리 단계: 순서, 단계명, 설명, 시간, 온도, 불 세기 |
| `substitutions` | 대체 재료와 근거 |

챗봇은 검색에 `recipes`(요리명과 `original_record->aliases`)와 `ingredients`를 쓰고, 답변 근거로는 `original_record`를 씁니다. 정규화된 하위 테이블은 냉장고 추천 등 팀의 다른 기능과 SQL 분석용입니다.
