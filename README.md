# Hi, Mate! 레시피 챗봇

저장된 레시피 DB(SQLite)를 근거로 요리 질문에 답하는 챗봇입니다. 질문 분석과 자연어 답변은 **OpenAI 호환 외부 API**가 맡고, 레시피 검색과 제외 재료 필터링은 Python이 직접 처리합니다. 웹 화면과 터미널(CLI) 두 가지로 실행할 수 있습니다.

## 1. 처리 흐름

```
질문 ──▶ ① 외부 API: 질문 분석 ──▶ ② SQLite 검색 + 제외 재료 필터 ──▶ ③ 답변
                (요리명·의도·제외 재료 JSON)        (Python)              │
                                                              ┌──────────┴──────────┐
                                                     전체 조리법(steps)       시간·재료·특정 단계(text)
                                                     저장된 단계를 그대로       외부 API가 검색된
                                                     번호 붙여 출력            레시피만 근거로 답변
```

1. 외부 API가 질문에서 요리명, 질문 의도, 제외 재료, 답변 유형, 조건 변경 방식을 JSON으로 추출합니다. Python이 이 JSON의 형식을 검증합니다.
2. Python이 SQLite에서 같은 이름의 레시피 후보를 찾습니다. 제외 재료가 들어 있는 후보는 뺍니다.
3. 조건에 맞는 후보가 여러 개면 웹에서는 사용자가 하나를 고릅니다. 이후 질문은 고른 레시피로만 답합니다.
4. 전체 조리법 요청이면 저장된 `steps`에 번호를 붙여 그대로 출력합니다(API 호출 없음). 그 밖의 질문이면 검색된 레시피를 근거로 외부 API가 답변을 만듭니다.

API 호출 횟수는 질문 하나에 **1회(분석만) 또는 2회(분석 + 답변)** 입니다.

## 2. 파일 구성

| 파일 | 역할 |
| --- | --- |
| `server.py` | 웹 화면과 HTTP API(`/api/status`, `/api/chat`, `/api/select`, `/api/reset`)를 제공합니다. 127.0.0.1에서만 열립니다. |
| `chat_service.py` | 웹 세션별 대화 상태, 후보 선택, 분석 → 검색 → 답변 순서를 관리합니다. 시작할 때 API 환경 변수 설정 여부를 확인합니다. |
| `chatbot.py` | 같은 흐름을 터미널에서 실행합니다. 단계별 처리 과정을 출력합니다. |
| `answer_api.py` | 환경 변수를 읽고 OpenAI 호환 `POST {BASE_URL}/chat/completions`를 호출합니다(`chat_completion`). 연결·HTTP·응답 형식 오류를 `AnswerAPIError`로 바꿉니다. |
| `rag_flow.py` | 질문 분석 프롬프트(`understand_question`), 분석 JSON 검증(`parse_analysis`), 제외 조건 계산(`resolve_conditions`), 답변 프롬프트(`build_rag_messages`), 조리 단계 출력(`format_step_answer`)을 담당합니다. |
| `recipe_store.py` | SQLite 스키마 생성, `data/recipes.json` 최초 적재, 레시피 조회, 제외 재료 검사를 담당합니다. |
| `data/recipes.json` | 최초 적재용 레시피 데이터입니다(현재 학습용 mock 50건). |
| `data/recipes.sqlite3` | 첫 조회 때 자동 생성되는 DB입니다. |
| `frontend/` | 모바일 크기 채팅 화면(`index.html`, `styles.css`, `app.js`)입니다. |
| `extract_recipe.py` | 복사한 블로그 글에서 외부 API로 레시피 정보를 추출해 초안 JSON을 만들고, 확인한 초안을 `recipes.json`에 추가합니다(7절). |
| `requirements.txt` | 추가 패키지가 없음을 기록합니다. 표준 라이브러리만 사용합니다. |
| `local_llm.py` | 예전 로컬 Qwen3-8B 코드입니다. **현재 실행 경로에서는 쓰지 않습니다.** |

## 3. 설치

Python 3.10 이상이 필요합니다. 프로젝트 폴더에서 PowerShell을 엽니다. `.venv`가 이미 있다면 이 단계는 건너뜁니다.

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

설치할 패키지는 없습니다. GPU와 모델 파일도 필요하지 않습니다.

## 4. 외부 API 연결

OpenAI Chat Completions 형식(`/chat/completions`, `Authorization: Bearer <키>`)을 지원하는 제공업체라면 어디든 쓸 수 있습니다. 서버나 CLI를 실행할 **같은 PowerShell 창**에서 환경 변수 세 개를 설정합니다.

```powershell
$env:ANSWER_API_BASE_URL = "https://api.openai.com/v1"
$env:ANSWER_API_KEY = "<API 키>"
$env:ANSWER_API_MODEL = "<제공업체의 모델 ID>"
```

| 변수 | 설명 |
| --- | --- |
| `ANSWER_API_BASE_URL` | `/chat/completions` 바로 앞까지의 주소입니다. 제공업체가 요구하면 `/v1` 같은 경로를 포함합니다. 끝의 `/chat/completions`는 코드가 붙입니다. 예시는 OpenAI 주소이므로 다른 제공업체는 해당 문서의 OpenAI 호환 주소로 바꿉니다. |
| `ANSWER_API_KEY` | 제공업체에서 발급한 API 키입니다. |
| `ANSWER_API_MODEL` | 제공업체의 모델 ID입니다. 질문 분석과 답변 생성에 같은 모델을 씁니다. |

- 위 `$env:` 설정은 그 PowerShell 창을 닫으면 사라집니다. 창을 새로 열 때마다 다시 설정합니다.
- API 키를 코드나 이 저장소의 파일에 적지 마세요.
- 요청 제한 시간은 30초입니다. 분석 단계에서 모델이 JSON을 코드 블록이나 설명과 함께 내보내도, 첫 번째 `{ ... }`만 읽어서 검증합니다.

**외부로 전송되는 데이터**

- 질문 분석: 질문, 최근 대화 4개, 현재 요리와 제외 재료, 선택한 레시피, DB의 요리명 전체와 재료 목록 전체
- 답변 생성: 질문, 최근 대화, 검색된 레시피 본문

## 5. 실행

### 웹

```powershell
.\.venv\Scripts\python.exe server.py
```

브라우저에서 http://127.0.0.1:8000 을 엽니다. 8000 포트를 다른 프로그램이 쓰고 있으면 `--port 8001`을 붙이고 http://127.0.0.1:8001 을 엽니다. 종료는 터미널에서 Ctrl+C입니다.

- 상단 상태 표시가 "대화할 준비가 됐어요 · 레시피 N개"이면 환경 변수가 설정된 상태입니다. 이 표시는 설정 여부만 확인하므로, 실제 연결은 첫 질문에서 확인됩니다.
- 환경 변수 없이 실행하면 터미널에 `API 설정 오류`가 출력되고 화면에는 "API 설정이 없어요"가 표시됩니다. 환경 변수를 설정한 뒤 서버를 다시 실행합니다.
- 대화는 브라우저 쿠키별로 서버 메모리에 보관됩니다. 새 대화 버튼을 누르거나 서버를 재시작하면 초기화됩니다. 질문은 한 번에 하나씩 처리합니다.

### CLI

```powershell
.\.venv\Scripts\python.exe chatbot.py
```

`종료`, `exit`, `quit`으로 끝내고 `초기화`로 대화 문맥을 지웁니다. 분석 JSON, 후보별 필터 결과, 근거 레코드를 단계별로 출력합니다.

### 동작 확인 예

| 질문 | 기대 동작 |
| --- | --- |
| 대파 없는 계란볶음밥 알려줘 | 후보 2개 중 대파가 든 후보를 제외하고, 마늘 버전의 저장 단계를 번호로 출력 |
| (이어서) 얼마나 걸려? | 같은 레시피를 유지하고 외부 API가 조리 시간 답변 |
| 김치찌개 만드는 법 | 후보 3개를 비교 카드로 보여 주고 선택을 요청 |

## 6. 오류와 대처

| 증상 | 원인과 대처 |
| --- | --- |
| 화면에 "API 설정이 없어요", 채팅 시 503 | 환경 변수 3개 중 하나 이상이 없습니다. 같은 창에서 설정 후 서버를 다시 실행하세요. |
| "외부 API 요청이 실패했습니다 (HTTP 401/403)" | API 키가 틀렸거나 권한이 없습니다. |
| "… (HTTP 404)" | `ANSWER_API_BASE_URL` 경로(`/v1` 포함 여부)나 모델 ID를 확인하세요. |
| "… (HTTP 429)" | 요청 한도나 잔액을 확인하세요. |
| "외부 API에 연결하지 못했습니다" | 주소, 네트워크, 30초 시간 초과를 확인하세요. |
| "검색 조건의 변경 방식을 파악하지 못했습니다" 등 | 모델의 분석 JSON이 형식에 맞지 않습니다. 다시 질문하거나 지시를 더 잘 따르는 모델로 바꾸세요. |

웹에서는 API 오류가 HTTP 502로, 분석 형식 오류가 422로 반환됩니다. CLI는 오류 메시지를 출력하고 다음 질문을 받습니다.

## 7. 레시피 데이터 추가 (네이버 메이트 글 등)

### 블로그 글에서 추출하기 (`extract_recipe.py`)

외부 API 환경 변수(4절)를 설정한 PowerShell에서 진행합니다.

1. 글 본문을 복사해 `raw/` 폴더에 UTF-8 텍스트 파일로 저장합니다(예: `raw/kimchi.txt`). `raw/`는 `.gitignore`에 의해 GitHub에 올라가지 않습니다.
2. 추출해서 초안을 만듭니다. `recipes.json`은 아직 바뀌지 않습니다.

   ```powershell
   .\.venv\Scripts\python.exe extract_recipe.py raw\kimchi.txt --url "https://blog.naver.com/..." --author "작성자"
   ```

   - 같은 이름의 `raw\kimchi.json` 초안이 저장되고 화면에 출력됩니다.
   - 기존 DB에 없는 재료명과, 추가 전에 고쳐야 할 부분(예: 글에 인분이 없음)이 함께 표시됩니다.
   - 선택 옵션: `--ad`(광고 글로 표시), `--like N`, `--comment N`(공감·댓글 수), `--platform`(기본값 `naver_blog`)
3. 초안을 원문과 비교해 고칩니다. 특히 재료명 통일, 빠진 단계, 지어낸 내용, `cooking_time`·`servings`를 확인하세요.
4. 확인한 초안을 추가합니다.

   ```powershell
   .\.venv\Scripts\python.exe extract_recipe.py --add raw\kimchi.json
   ```

   검증에 실패하거나 같은 URL의 레시피가 이미 있으면 추가하지 않습니다. 추가한 뒤에는 아래 "DB 다시 만들기"를 진행합니다.

추출 규칙: 재료는 이름만 `ingredients`에 넣고, 양은 원문 표현 그대로 `ingredient_amounts`에 넣습니다. 이미 있는 재료명이 있으면 그 이름에 맞춥니다(예: 파 → 대파). 단계는 조리 동작만 남깁니다. 시간과 인분은 글에 적혀 있을 때만 채웁니다. 원문 전체와 기존 재료명 목록이 외부 API로 전송됩니다.

### 데이터 형식

`data/recipes.json`은 레시피 객체의 배열입니다. 글을 직접 옮겨 적을 때는 아래 형식을 따릅니다. `ingredient_amounts`는 선택 필드로, 추출 스크립트로 추가한 레시피에 들어갑니다.

```json
{
  "recipe_name": "계란볶음밥",
  "ingredients": ["밥", "계란", "대파", "식용유", "간장"],
  "ingredient_amounts": {"밥": "1공기", "계란": "2개"},
  "cooking_time": 10,
  "cooking_tool": ["프라이팬"],
  "cuisine": "한국",
  "difficulty": "easy",
  "category": "볶음밥",
  "servings": 1,
  "hashtag": ["간단요리", "계란"],
  "source": {"platform": "naver_blog", "author": "작성자", "url": "https://blog.naver.com/..."},
  "like": 0,
  "comment": 0,
  "is_ad": false,
  "text": "레시피 요약",
  "steps": ["1단계 설명", "2단계 설명"]
}
```

- **필수 검증(적재 실패 조건):** `ingredients`와 `steps`는 비어 있지 않은 문자열 배열이어야 합니다. 한 레시피 안에서 같은 재료가 두 번 나오면 안 됩니다. `cooking_time`(분)과 `servings`는 양의 정수여야 합니다.
- `difficulty`는 화면에서 `easy`, `medium`이 아니면 모두 "어려움"으로 표시됩니다.
- 같은 `recipe_name`을 여러 개 넣으면 후보가 되어 사용자가 고르게 됩니다. 요리명 검색은 띄어쓰기와 대소문자를 무시하고 일치 여부로 찾습니다.
- 제외 재료 검사는 재료명이 정확히 같을 때만 걸립니다. 예를 들어 "대파"와 "파"는 다른 재료입니다. 재료명을 통일해 주세요.
- 나머지 필드는 DB의 `metadata`에 JSON으로 그대로 보관되고 답변 근거로 함께 전달됩니다.

**DB 다시 만들기:** DB는 처음 조회할 때 한 번만 적재됩니다. JSON을 고친 뒤에는 서버와 CLI를 모두 종료하고, `data/recipes.sqlite3`를 다른 폴더로 옮긴 다음 다시 실행합니다.

**참고:** 화면의 근거 카드(`frontend/app.js`)와 CLI 출력(`chatbot.py`)에는 "학습용 mock 데이터"라는 문구가 고정되어 있습니다. 실제 글로 바꾸면 이 문구도 함께 수정해야 합니다. 다른 사람의 글을 옮길 때는 출처(`source`)를 남기고 저작권과 이용 조건을 확인하세요.

## 8. DB 구조

| 테이블 | 내용 |
| --- | --- |
| `recipes` | id, 요리명, 검색용 정규화 이름(`name_key`, 인덱스), 조리 시간, 인분, 나머지 필드(`metadata` JSON) |
| `ingredients` | 재료명(중복 없음) |
| `recipe_ingredients` | 레시피별 재료와 원래 순서(`position`) |
| `recipe_steps` | 레시피별 조리 단계와 원래 순서(`position`) |

DB 버전은 `PRAGMA user_version = 1`로 표시합니다. 요리명은 SQL 파라미터로만 전달합니다.
