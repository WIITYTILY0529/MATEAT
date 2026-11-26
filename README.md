# Python FastAPI MiniApp Template

VibeHub에서 업무용 미니앱을 빠르게 시작하기 위한 기본 템플릿입니다. 포털에서 GitLab
저장소를 만들면 이 구조가 초기 커밋으로 들어가며, AI 코딩 도구가 `AGENTS.md`의 지침을
따라 업무 화면과 API를 확장할 수 있습니다.

## 구성

- `app.py`: FastAPI 앱 진입점입니다. `/`, `/health`, `/healthz`와 표준 OIDC 로그인 예제를 제공합니다.
- `app-manifest.yaml`: 포털이 앱 실행 조건과 health check를 확인하는 계약입니다.
- `.env.example`: 로컬/배포 환경에서 필요한 변수 이름만 둡니다.
- `.gitlab-ci.yml`: 이미지를 빌드하고 포털 Webhook으로 배포를 요청합니다.
- `AGENTS.md`: AI 코딩 도구가 유지해야 할 런타임/배포 제약입니다.
- `prompts/first-app.md`: 첫 앱 구현을 AI에게 요청할 때 쓸 수 있는 프롬프트입니다.

## 로컬 실행

```bash
./scripts/dev.sh
```

브라우저에서 `http://localhost:3000`을 열어 확인합니다. 포털이 상태를 확인할 때는
`/healthz`를 호출합니다.

## 공용 스킬 동기화

초기 샘플코드에는 기본 스킬 스냅샷이 `.claude/skills/<slug>/SKILL.md`와
`.codex/skills/<slug>/SKILL.md`에 포함되어 있습니다. 작업을 시작하기 전에 OS에 맞는
동기화 스크립트를 실행해 Hub의 최신 공용 스킬로 최신화하세요. 스크립트는
`MINIAPP_HUB_URL` 환경변수 또는 `.env.base`에서 Hub URL을 읽어 `/api/shared-skills`
피드를 호출하고 추가/갱신만 수행합니다. 로컬 스킬은 삭제하지 않으며, Hub URL이 없거나
네트워크가 없으면 건너뜁니다.

```bash
# macOS / Linux
sh scripts/sync-skills.sh

# Windows (cmd.exe)
scripts\sync-skills.cmd
```

VibeHub가 앱을 만들면 `MINIAPP_APP_ID`, `MINIAPP_HUB_URL`, `MINIAPP_OIDC_ISSUER`,
`MINIAPP_OIDC_CLIENT_ID`, `MINIAPP_OIDC_CLIENT_SECRET`, `MINIAPP_OIDC_REDIRECT_URI`가 배포 변수로
주입됩니다. 관리형 도메인에서는 `MINIAPP_AUTH_JWT_*` 공개 검증 설정도 함께 주입되며, 템플릿은
Hub의 공유 HttpOnly JWT를 RS256으로 검증해 자동 로그인합니다. JWT가 없거나 커스텀 도메인·localhost인
경우 로그인 버튼은 `/auth/login`으로 이동하고, `/auth/callback`이 표준 OIDC code를 token으로 교환한
뒤 이 미니앱의 자체 세션을 만듭니다. 사용자 저장 키는 `sub`를 사용하고, `email` 같은 profile claim은
바뀔 수 있는 표시 정보로 취급하세요. 공개 JWK로 토큰을 검증할 수만 있으며 토큰을 서명할 수 없습니다.
사용자 세션이 필요한 화면은 첫 진입에서 업무 화면을 렌더링하기 전에 미니앱 자체 세션을 확인합니다.
자체 세션이 없으면 민감한 데이터나 업무 기능을 노출하지 말고 `/auth/login` 진입을 바로 제공합니다.
포털 iframe 안에서 OIDC 화면을 직접 진행하지 말고 `target="_blank"` 또는 동등한 top-level 탭/창으로
열어 `/auth/callback`에서 세션을 만든 뒤 돌아오게 합니다. `next` 같은 내부 복귀 경로는 허용하지만
URL 인자에 token, secret, authorization code, 사용자 정보를 넣지 않습니다.

로컬에서 OIDC callback을 테스트하려면 앱 상세 화면의 `로컬 개발용 표준 OIDC 설정`에서 포트를
등록하고 생성된 `.env` 값을 사용하세요. 미니앱 개발자는 Hub 저장소 명령을 실행하지 않습니다.
Hub 접근 권한이 없다면 Hub 운영자에게 로컬 테스트용 `.env` 블록 발급을 요청하세요.

발급된 `.env` 블록을 이 템플릿 checkout에 넣은 뒤 `./scripts/dev.sh`로 실행합니다. Hub의 Django
세션 쿠키는 공유하지 않으며, 관리형 도메인에만 별도의 사용자 식별 JWT가 공유됩니다.

운영 로그인에서 `/auth/login`은 302로 이동했지만 `/auth/callback?...`이 `callback 401`로 끝나면
업무 권한보다 OIDC 계약을 먼저 확인합니다. `/auth/login`과 `/auth/callback`은 로그인 보호 미들웨어
뒤에 두지 말고, callback 유효성은 OIDC `state`와 `nonce`로 검증하세요. authorize 요청과 token 교환은
같은 `redirect_uri`를 써야 하며, 그 값은 `MINIAPP_OIDC_REDIRECT_URI` 그대로여야 합니다.
`MINIAPP_OIDC_CLIENT_SECRET`은 서버 런타임에서 비어 있지 않게 읽고, 배포 코드에서 샘플 secret이나
새 client를 만들지 마세요. 실패 로그에는 issuer, redirect URI, 누락 env, state cookie 여부, upstream
HTTP 상태만 남기고 authorization code, token, secret, session cookie 같은 민감한 값은 기록하지 않습니다.

## 운영 접속 장애 대응

운영에서 앱이 열리지 않으면 Hub 운영자가 앱 상세의 `앱 설정 > 운영`에서 컨테이너 상태, 헬스체크,
로그를 먼저 확인합니다. 미니앱 개발자는 Hub 저장소 명령, DB 수정, 서버 쉘 접속을 직접 수행하지
않습니다.

- 컨테이너가 실행 중인지, 현재 image tag/digest가 기대한 배포인지, `/healthz`가 200을 반환하는지
  확인합니다. FastAPI 앱이 `PORT`로 listen하고 있는지와 `app-manifest.yaml`의 port/health 설정이
  실제 route와 같은지 맞춥니다.
- 로그에서 시작 오류, 포트 바인딩 실패, 필수 환경변수 누락, 외부 API/DB 접속 실패, 저장공간 경로
  오류를 찾습니다. `/auth/callback`의 `callback 401` 또는 `invalid_client`는 업무 권한 문제가 아니라
  OIDC redirect URI, client id/secret, state/nonce 유지 문제로 봅니다.
- 환경변수, 리소스 연결, OIDC secret, redirect URI를 바꾼 직후라면 Hub 운영자/관리자가 런타임
  환경변수 동기화와 앱 재시작 또는 재배포를 처리합니다. 앱 코드는 샘플 secret으로 fallback하거나
  배포 중 새 client를 만들지 않습니다.
- 일시적인 프로세스 hang은 한 번 재시작해 볼 수 있지만 같은 로그가 반복되면 최근 배포 이력에서 직전
  정상 image tag로 되돌리거나 수정 이미지를 다시 배포합니다.
- 앱 로그에는 app id, image tag/digest, issuer, redirect URI, 누락된 환경변수 이름, state cookie
  존재 여부, upstream HTTP 상태만 남깁니다. authorization code, token, raw client secret, session
  cookie, DB 비밀번호는 기록하지 않습니다.

## 저장공간이 필요한 경우

앱 재생성이나 재배포 후에도 유지해야 하는 업로드, 생성 결과, SQLite/파일 DB, 사용자 설정, 보존 로그가
있다면 앱 상세의 `앱 설정 > 저장공간`에서 저장공간을 추가해야 합니다. 기본 경로는 `AGENTS.md`의
`저장공간 / 오래 보관할 데이터` 섹션을 따르세요.

영구 저장 경로 기준은 `AGENTS.md`를 따르세요. 임시 저장인 `/tmp`에는 앱을 다시 만들거나 다시
배포한 뒤에도 남아야 하는 데이터를 넣지 않습니다.
저장공간은 자동 백업이 아니며 앱 삭제 시 함께 삭제됩니다. 보존 기간과 복원은 Hub 운영자가 관리합니다.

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

## AI에게 첫 기능 요청하기

1. `prompts/first-app.md`를 열고 업무 이름, 사용자 역할, 입력값, 결과 형식을 채웁니다.
2. AI 코딩 도구에게 작성한 프롬프트를 전달합니다.
3. AI가 `app.py`를 수정하더라도 `/healthz`, `PORT`, `Dockerfile`, `.gitlab-ci.yml` 계약은
   유지해야 합니다.
4. 환경변수가 새로 필요하면 실제 값은 넣지 말고 `.env.example`과 `app-manifest.yaml`에
   변수 이름만 추가합니다.

## 완료 검증

기능을 바꾼 뒤 최소한 아래 명령을 확인합니다.

```bash
python -m compileall app.py
./scripts/dev.sh
```

실행 중인 상태에서 다음 주소도 확인합니다.

- `http://localhost:3000`
- `http://localhost:3000/healthz`

## 컨테이너 빌드

```bash
docker buildx build --platform linux/amd64 -t my-miniapp .
docker run --rm -p 3000:3000 my-miniapp
```

VibeHub 운영 배포 서버는 `linux/amd64` 이미지를 pull하므로, registry에 올릴 때도
재현 가능한 태그와 `linux/amd64` 플랫폼을 사용하세요.

## 배포 흐름

포털에서 GitLab 저장소로 시작하면 `vibehub` Kubernetes 러너용 Podman `.gitlab-ci.yml`, Hub 제공 변수,
GitLab Deploy Token이 자동으로 준비됩니다. 직접 만든 저장소를 Hub에 연결한 경우에도
Registry용 GitLab Deploy Token은 자동으로 준비됩니다. 앱 상세 화면의 `CI/CD 수동 연동`
안내에 따라 Hub 제공 변수와 `.gitlab-ci.yml`을 등록한 뒤 push하세요.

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
연결됐는지 점검하고 복구해야 합니다. 관리형 도메인의 서버형 앱은 `MINIAPP_AUTH_JWT_*` 환경변수와
공유 HttpOnly 쿠키로 사용자 신원을 확인할 수 있습니다. 이 JWT는 권한 증명이 아니므로 앱 공개조건,
사용자 활성 상태, 팀/역할 변경과 IP 제한은 계속 ForwardAuth에 맡깁니다. 공유 JWT가 도달하지 않는
커스텀 도메인과 localhost에서는 표준 VibeHub OIDC 로그인을 사용하세요.
