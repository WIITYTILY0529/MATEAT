# MATEat · 에이전트 통합 구현

최종 HTML의 19개 설계에 대응하는 현재 앱의 17개 화면 분기를 유지하고, 이전 `mateat-agent`의 실행·검증·저장 로직을 같은 앱 서버에 연결했다. Supabase v3는 읽기 전용 원본이며 개인 상태는 별도 SQLite에 계정별로 저장한다.

## 실행 구조

질문 → 학교 MiWork 의도 해석 → 공통 ToolExecutor → 조건/상태 검사 → 근거 답변 검사 → 원자 저장 → 화면 갱신.
버튼은 같은 실행기에 구조화 명령을 보내며 모델 없이 검색 목록·선택·단계 이동·완료·저장 기능을 사용한다.

`integration_api.py`가 화면의 `/api/...` 계약을 제공하고, `integration_service.py`가 실행기와 v3 어댑터를 조합한다. `mateat/v3.py`는 원본과 미상 값을 보존한다. 실행기는 Supabase 자료·검토 기록·조리 상태를 확인하며 수치 가중치를 적용하지 않는다.

## 구현한 흐름

- 계정별 프로필·냉장고·수량/단위·디자인·선반 순서 저장.
- 대화와 버튼의 선택·준비·조리 단계·완료 상태 공유 및 재접속 재개.
- 요청 ID/기대 버전·소유권 검사, 중복 완료·중복 수량 차감 방지.
- 별점·메모·레시피북·실행별 완료 이력·검색 시각/횟수 저장.
- 기존 브라우저 자료는 본인 확인 후 한 번 가져오기. 예시 재료는 가져오지 않고 과거 시각은 미확인으로 유지.
- 표준 재료 수동 매핑은 확인을 거치며 호환되는 수량만 합산.
- 미검토 자료는 원문 안내 범위로 표시. 생략/대체 변경은 원본 및 변경 조리법의 검토 승인과 사용자 확정 필요.
- 답변 인용·수치 검사는 제한적 검사이며 의미·식품 안전성 전체의 검증은 아니다.
- 단계 TTS와 선택형 음성 명령 입력. 마이크 미지원/권한 오류 시 버튼 사용.

## 로컬 실행

Python 3.11 이상에서 `pip install -r requirements-dev.txt` 후 `entrypoint.cmd`(Windows) 또는 `python app.py`를 실행한다. 포트는 `PORT`, 기본 3000이다.

로컬 실행에는 `MATEAT_API_TOKEN`을 충분히 긴 임의 값으로 설정하고 화면의 로컬 연결에 입력한다. 브라우저나 저장소에 토큰을 저장하지 않는다. 실제 값은 커밋하지 않는다. Supabase는 기존 `SUPABASE_URL`·`SUPABASE_KEY`를 유지하며 서비스 역할 키를 요구하지 않는다.

학교 모델은 자동 주입되는 `MINIAPP_LLM_BASE_URL`·`MINIAPP_LLM_API_KEY`와 `MATEAT_MIWORK_MODEL`을 사용한다. 기존 `ANSWER_API_*`는 HTTPS 학교 도메인의 게이트웨이로 확인될 때만 호환된다. 개인 제공자로 자동 전환하지 않는다. SDK의 호환 전송 형식은 호출 제공자와 별개다.

## 학교 환경 확인

1. 앱 `mateat-chatbot`의 학교 AI Agent 접근 승인/키 발급. 모델 연결이 없으면 질문은 준비 안내를 반환하고 버튼 흐름은 별도 동작한다.
2. **앱 설정 > 저장공간 > 앱 데이터(`/app/data`)**를 확인. 마운트가 없으면 개인 데이터 API는 503으로 보호한다. 실제 학교 계정의 설정 저장·재접속·컨테이너 재시작 보존을 확인했다.
3. 주입된 공유 JWT 쿠키/JWK/issuer/audience와 앱 원본 주소 확인. JWT의 역할 주장은 검토 권한으로 사용하지 않는다. 검토자는 운영자가 `MATEAT_REVIEWER_IDS`로 지정한다.
4. 실제 학교 계정·Supabase·모델·재배포 보존·백업/복구를 확인한다. 로컬 합성 검사의 통과를 운영 확인으로 바꾸어 기록하지 않는다.

플랫폼 변수·기존 Supabase 원본·실제 사용자 데이터는 이 변경에서 수정하지 않았다. `GET /healthz`는 의존 서비스 상태와 관계없이 빠르게 200을 반환한다. 컨테이너는 일반 사용자로 서버를 실행한다.

## 검증

`python -m pytest -q`, `node --check frontend/app.js`, `python -m compileall -q mateat integration_api.py integration_service.py integrated_server.py`.
Windows 제한 환경에서 TestClient의 로컬 소켓이 차단되면 루프백 통신을 허용한 실행 환경이 필요하다. 제품 코드의 인증을 끄는 방식으로 우회하지 않는다.

로컬 UI 검사 서버는 `tests/ui_server.py`이며 **외부 DB/실모델을 호출하지 않는 검사용 자료와 모델**을 사용한다. 이 서버는 학교 배포 진입점이 아니다. 현재 학교 배포와 통합 브랜치 검증의 적용 대상을 분리해 기록한다.

상세 변경/검증 기록은 `docs/INTEGRATION_STATUS.md`, 재사용 원본 지문은 `docs/REUSE_MANIFEST.json`을 따른다. 원래 앱의 자료 제출 페이지와 Supabase SQL 파일은 유지했다.

자료 등록 도구는 `extract_recipe.py`와 `share/build_submit_page.py`다. `answer_api.py`는 이 추출 도구에서 사용하므로 필요하며, `recipe_store.py`는 앱과 등록 도구의 Supabase 읽기를 제공한다. `tests/ui_server.py`는 격리된 UI 검증용 진입점이다.
