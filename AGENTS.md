# MiniApp Template Agent Guide

이 저장소는 VibeHub에서 실행되는 업무용 미니앱입니다. 사용자가 자연어로 기능을 요청하면
작고 검증 가능한 변경으로 구현하세요. 기본 목표는 "포털에서 생성된 뒤 바로 실행, 빌드, 배포되는
FastAPI 미니앱"을 깨뜨리지 않고 업무 화면과 API를 확장하는 것입니다.

## 반드시 유지할 계약

- FastAPI 앱의 기본 진입점은 `app.py`입니다.
- 포트는 `PORT` 환경변수를 따르고 기본값은 `3000`입니다.
- `/healthz`는 항상 빠르게 `{"ok": true}`를 반환해야 합니다.
- 컨테이너는 `linux/amd64`에서 동작해야 하며 `Dockerfile`의 실행 명령은 앱 시작에 충분해야 합니다.
- `app-manifest.yaml`의 `id`, `entrypoint`, `port`, `health.path`, `build.platform`은 실제 코드와 맞아야 합니다.
- `.gitlab-ci.yml`은 GitLab 기본 Registry 변수(`CI_REGISTRY*`)로 이미지를 빌드/push하고
  포털이 생성한 앱별 Webhook URL 값으로 배포 결과를 알리는 흐름을 유지해야 합니다.
  런타임 pull 인증은 GitLab Deploy Token 변수(`CI_DEPLOY_USER`, `CI_DEPLOY_PASSWORD`) 계약을 따릅니다.
  Hub가 관리하는 `vibehub` Kubernetes 러너의 Podman과 GitLab Registry 인증 계약은
  변경하지 않습니다.
- 실제 API 키나 비밀번호를 저장소에 커밋하지 마세요. 필요한 변수는 `.env.example`과
  `app-manifest.yaml`의 `env.required`에 이름만 추가합니다.
- 관리형 도메인 로그인은 Hub가 공유한 HttpOnly JWT를 `MINIAPP_AUTH_JWT_PUBLIC_JWK`로 RS256
  검증하는 방식을 우선합니다. issuer, audience, kid, exp/nbf/iat, sub, jti를 모두 검증하고 허용
  알고리즘을 RS256으로 고정합니다. 공개 JWK만 사용하며 서명키를 생성하거나 추정하지 않습니다.
- 공유 JWT가 없는 커스텀 도메인과 localhost에서는 표준 OIDC Authorization Code Flow를 사용합니다.
  `/auth/login`은 Hub authorization endpoint로 이동하고 `/auth/callback`은 code를 token으로 교환해
  자체 세션을 만듭니다. `MINIAPP_OIDC_CLIENT_SECRET`은 서버에서만 사용합니다.
- 세션 쿠키 서명 키 `MINIAPP_SESSION_SECRET`은 Hub가 컨테이너 기동 시 앱별로 주입하고 재배포해도
  값이 유지됩니다. 공개된 기본값으로 대체하면 세션을 위조할 수 있으므로, 값이 없으면 템플릿이 기동을
  중단(fail-fast)합니다. 코드에서 새로 만들지 말고 런타임 환경변수에서 그대로 읽습니다.
- iframe으로 열렸고 자체 세션이 없으면 `miniapp:auth-required`를 Hub 셸에 postMessage로 보내
  최상위 창에서 OIDC를 시작하고, `/auth/login`은 검증한 `return_to`를 세션에 저장했다가
  `/auth/callback`에서 그 값으로 복귀시킵니다. `return_to`는 same-origin 상대 경로나 신뢰하는 Hub
  origin만 허용합니다(오픈 리다이렉트 금지).
- 사용자 세션이 필요한 화면은 첫 진입에서 업무 화면을 렌더링하기 전에 미니앱 자체 세션을 확인합니다.
  자체 세션이 없으면 민감한 데이터나 업무 기능을 노출하지 말고 `/auth/login` 진입을 바로 제공합니다.
  포털 iframe 안에서 OIDC 화면을 직접 진행하지 말고 `target="_blank"` 또는 동등한 top-level 탭/창으로
  열어 `/auth/callback`에서 세션을 만든 뒤 돌아오게 합니다. `next` 같은 내부 복귀 경로는 허용하지만
  URL 인자에 token, secret, authorization code, 사용자 정보를 넣지 않습니다.
- `/auth/login`이 302로 Hub에 보낸 뒤 `/auth/callback?...`이 `callback 401`로 끝나면 업무 권한
  문제가 아니라 OIDC 계약이 깨진 것입니다. `/auth/login`과 `/auth/callback`은 로그인 보호 미들웨어,
  권한 검사, API key 검사 뒤에 두지 말고, callback 유효성은 OIDC `state`와 `nonce`로 검증합니다.
  authorize 요청과 token 교환에는 `MINIAPP_OIDC_REDIRECT_URI` 값을 같은 `redirect_uri`로 그대로
  사용하고, `MINIAPP_OIDC_CLIENT_SECRET`은 서버 런타임 환경변수에서 비어 있지 않게 읽습니다.
  실패 로그에는 issuer, redirect URI, 누락 env, state cookie 여부, upstream HTTP 상태만 남기고
  authorization code, token, secret, session cookie 같은 민감한 값은 기록하지 않습니다.
- 사용자에게 보이는 기본 문구는 한국어로 작성합니다.

## HTTPS / 혼합 콘텐츠 방지

운영 미니앱은 HTTPS로 제공되는 주소 안에서 열릴 수 있으므로 혼합 콘텐츠를 만들지 않습니다.
브라우저에서 실행되는 요청(`fetch`, `<img>`, `<script>`, `<link>`, iframe, CSS URL)은 운영 배포에서
`http://`를 사용하지 않습니다.

- 앱 내부 API와 정적 파일은 배포 호스트를 포함한 HTTPS 절대 URL 대신 `/api/...`, `/static/...` 같은 same-origin
  상대 경로를 기본으로 사용합니다.
- Hub나 외부 서비스 호출이 필요하면 브라우저에는 HTTPS URL만 노출합니다. HTTP만 지원하는 내부 서비스나
  `http://service:port` 컨테이너 주소는 HTML/JS/CSS에 렌더링하지 말고, FastAPI 백엔드가 서버 간 통신으로
  호출한 뒤 상대 경로 API로 프록시합니다.
- `http://localhost`와 `http://127.0.0.1`은 로컬 개발 확인에서만 허용합니다.

## 구현 원칙

- 사용자의 업무 흐름을 먼저 파악한 뒤 한 화면에서 바로 쓸 수 있는 최소 기능으로 시작합니다.
- 화면, API, 상태 계산을 한 파일에 두더라도 함수 경계를 명확히 나눕니다.
- 입력 검증 실패, 처리 실패, 성공 결과는 사용자 화면에 한국어로 표시합니다.
- 임시 파일, 업로드 결과, 샘플 데이터가 필요하면 저장소 밖 런타임 경로나 환경변수로 위치를 분리합니다.
- 새 패키지는 정말 필요한 경우에만 `requirements.txt`에 추가하고, 추가 이유가 코드에서 드러나게 합니다.
- 포털/배포 관련 변수명은 임의로 바꾸지 않습니다.

## 저장공간 / 오래 보관할 데이터

앱이 재생성되거나 재배포되어도 유지되어야 하는 데이터는 코드 저장소나 컨테이너 임시 파일시스템에만
두지 않습니다. 사용자 업로드, 생성 결과, SQLite/파일 DB, 사용자 설정, 재배포 후 보존할 로그가
생기면 앱 설정의 `저장공간` 탭에서 저장공간을 추가해야 합니다.

- 앱 데이터: `/app/data`
- 업로드 파일: `/app/uploads`
- 로그 파일: `/app/logs`
- 설정 파일: `/app/config`
- 임시 캐시: `/tmp`

영구 저장은 `/app/data`, `/app/uploads`, `/app/logs`, `/app/config` 중 목적에 맞는
경로를 쓰고, 임시 저장은 `/tmp`만 사용합니다. `/tmp`는 캐시 전용입니다. 앱 재생성 후 보존할 데이터는
`/tmp`에 쓰지 말고 위의 앱 내부 경로를 사용하세요.

저장공간은 자동 백업을 의미하지 않습니다. 앱 삭제 시 저장공간도 함께 삭제되며, 보존 기간과
복원은 Hub 운영자 책임입니다. 코딩 완료 후 재배포 뒤에도 데이터가 남아야 한다고 판단되면
사용자에게 `앱 설정 > 저장공간`에서 어떤 프리셋과 앱 내부 경로를 추가해야 하는지 명시해 보고합니다.

## 운영 접속 장애 대응

운영에서 앱이 열리지 않는다고 보고되면 Hub 내부 명령을 미니앱 개발자에게 안내하지 않습니다. Hub
운영자는 앱 상세의 `앱 설정 > 운영`에서 컨테이너 상태, 헬스체크, 로그를 보고 원인을 좁힙니다.

- FastAPI 앱은 시작 시 `PORT`, `/healthz`, 필수 환경변수 누락, 외부 API/DB 연결 실패, 저장공간 경로
  오류를 로그로 식별 가능하게 남깁니다.
- OIDC 실패는 `callback 401`, `invalid_client`, issuer, redirect URI, 누락 env, state cookie 존재
  여부, upstream HTTP 상태처럼 조치 가능한 정보로 기록합니다.
- authorization code, token, `MINIAPP_OIDC_CLIENT_SECRET`, session cookie, DB 비밀번호 원문은
  로그·화면·오류 응답에 남기지 않습니다.
- 환경변수, OIDC secret, redirect URI, 리소스 연결을 바꾼 뒤의 런타임 환경변수 동기화와 앱 재시작
  또는 재배포는 Hub 운영자/관리자 조치로 설명합니다.

## 변경 순서

1. 사용자가 요청한 업무 이름, 입력값, 결과 형식을 짧게 정리합니다.
2. `app.py`에서 `/healthz`를 유지한 채 화면과 필요한 API만 추가합니다.
3. 새 환경변수가 있으면 `.env.example`과 `app-manifest.yaml`에 이름만 반영합니다.
4. 파일 저장이 필요한 기능이면 `저장공간 / 오래 보관할 데이터` 기준에 맞춰 기본 경로를 정하고,
   완료 보고에 필요한 저장공간 설정을 포함합니다.
5. 로컬 실행과 문법 확인을 통과시킵니다.
6. 변경한 동작과 확인 명령을 사용자에게 간단히 보고합니다.

## 확인 명령

```bash
python -m compileall app.py
./scripts/dev.sh
```

`./scripts/dev.sh` 실행 후 브라우저에서 `http://localhost:3000`과 `http://localhost:3000/healthz`를
확인합니다.

## 공용 스킬 동기화

초기 샘플코드에는 기본 스킬 스냅샷이 `.claude/skills/<slug>/SKILL.md`와
`.codex/skills/<slug>/SKILL.md`에 포함되어 있습니다. 작업을 시작하기 전에 OS에 맞는
동기화 스크립트를 실행해 Hub의 최신 공용 스킬로 최신화하세요. 스크립트는
`MINIAPP_HUB_URL` 환경변수 또는 `.env.base`에서 Hub URL을 읽어 `/api/shared-skills`
피드를 호출해 각 스킬을 추가/갱신하며 로컬 스킬을 삭제하지 않습니다. Hub URL이 없거나
네트워크가 없으면 조용히 건너뛰므로 항상 먼저 실행해도 안전합니다.

```bash
# macOS / Linux
sh scripts/sync-skills.sh

# Windows (cmd.exe)
scripts\sync-skills.cmd
```

## 로컬 개발 환경변수 (.env.base)

`.env.base`는 VibeHub가 앱 생성 시 자동 생성한 실제 설정값입니다
(허브 주소, 앱 아이디, OIDC issuer/client id — 시크릿 제외).
로컬 개발 시 이 파일을 `.env`로 복사한 뒤,
`MINIAPP_OIDC_CLIENT_SECRET`을 Hub 앱 설정 페이지에서 복사해 채우세요.
`.env`는 절대 커밋하지 마세요(`.gitignore`에 포함됨).

## Hub edge access

배포된 앱 URL의 공개조건은 VibeHub의 Traefik ForwardAuth가 적용합니다.
`/_vibehub/access/callback`은 VibeHub가 앱별 접근 쿠키를 설정하기 위해 예약한 경로이므로 앱이
endpoint를 구현하거나 가로채면 안 됩니다. VibeHub는 로그인된 VibeHub 화면에서 앱 호스트로 의도적인 cross-origin POST를
보내므로 요청의 Origin은 앱 Origin이 아니라 VibeHub Origin일 수 있습니다.
전역 로그인·CSRF·Origin/Referer·unsafe-method 미들웨어는 다른 검사를 적용하기 전에 이 경로를
그대로 통과시켜야 합니다. FastAPI/Starlette에서는 경로 확인 직후 `return await call_next(request)`,
Express 계열에서는 `next()`와 동등한 처리를 사용하고 403·redirect·login response를 만들지 않습니다.
이 경로가 미니앱 로그에 나타나면 앱에서 VibeHub Origin을 허용하거나
토큰 처리 로직을 만들지 말고, VibeHub 운영자가 전용 Traefik edge routing이 VibeHub backend로
연결됐는지 점검하고 복구해야 합니다. 관리형 도메인의 서버형 앱은 공유 JWT로 사용자를 식별하되 이를
앱 권한 증명으로 사용하지 않습니다. 사용자 활성 상태, 앱 권한과 IP 제한은 ForwardAuth가 판단합니다.
커스텀 도메인과 localhost에서는 표준 VibeHub OIDC 로그인을 계속 사용하세요.
