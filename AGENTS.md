# 프로젝트 작업 지침

## 개요
한국어 레시피 RAG 챗봇입니다. 로컬 Qwen3-8B 모델과 JSON 레시피를 사용하며, Python 서버와 순수 HTML/CSS/JavaScript 화면으로 구성됩니다.

## 파일 구조
- `chatbot.py`: CLI 챗봇 진입점.
- `server.py`: 정적 화면과 채팅 API를 제공하는 표준 라이브러리 HTTP 서버.
- `chat_service.py`: 대화 상태, 레시피 선택, 모델 요청 처리.
- `local_llm.py`: CUDA GPU에서 4비트 Qwen 모델 로딩 및 응답 생성.
- `rag_flow.py`: 질문 분석과 레시피 기반 응답 흐름.
- `recipe_store.py`: 레시피 JSON 로딩, 검색, 제외 재료 확인.
- `data/recipes.json`: 실행에 필요한 학습용 레시피 데이터.
- `frontend/`: 웹 화면의 HTML, CSS, JavaScript.
- `WEB_README.md`: 웹 실행 방법과 기능 설명.

## 실행 환경
- Windows PowerShell과 프로젝트의 `.venv`를 사용합니다.
- 웹 서버: `.\.venv\Scripts\python.exe server.py`
- 포트 변경: `.\.venv\Scripts\python.exe server.py --port 8001`
- CLI: `.\.venv\Scripts\python.exe chatbot.py`
- 기본 웹 주소: `http://127.0.0.1:8000`.
- 모델 실행에는 CUDA 지원 PyTorch, Transformers, BitsAndBytes 및 호환 GPU가 필요합니다.
- 모델은 `models/`의 로컬 캐시에서만 읽습니다. 모델 다운로드나 GPU 모델 로딩은 작업 검증에 꼭 필요한 경우에만 수행합니다.
- CLI와 웹 서버를 동시에 실행하면 모델이 중복 로딩되므로 피합니다.
- 현재 `requirements.txt`는 없습니다. 의존성 변경 시 실제 사용 패키지와 호환성을 확인해 작성합니다.

## 변경 원칙
- 기존 구조와 한국어 사용자 인터페이스를 유지하고, 요청에 필요한 범위만 변경합니다.
- 레시피 검색 결과를 응답 근거로 사용하며, 제외 재료 조건과 선택한 레시피의 대화 문맥을 보존합니다.
- 전체 조리법은 데이터의 `steps` 순서를 유지합니다.
- 서버의 로컬 바인딩, 요청 검증, 세션 분리, GPU 요청 직렬화를 유지합니다.
- 파일은 UTF-8로 저장합니다.
- `.gitignore`는 허용 목록 방식입니다. 새 필수 파일을 추가하면 해당 경로도 명시적으로 허용합니다.
- 가상환경, 모델 가중치, 캐시, 로그, 비밀 설정은 Git에 포함하지 않습니다.

## 검증
- 변경한 Python 파일은 `.\.venv\Scripts\python.exe -m py_compile <파일 경로>`로 문법을 확인합니다.
- 검색 로직 변경은 모델을 로딩하지 않는 작은 입력으로 레시피 조회와 제외 조건을 확인합니다.
- 화면 또는 API 변경은 실행 환경이 준비된 경우 관련 흐름을 직접 확인합니다.
- 검증을 위해 새 테스트 체계나 패키지를 불필요하게 도입하지 않습니다.
- 작업 완료 시 변경 내용, 수행한 검증, 실행하지 못한 검증을 간단히 보고합니다.
