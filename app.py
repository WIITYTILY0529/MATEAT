import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from html import escape
from importlib.util import find_spec
from urllib.parse import urlparse

import jwt
import uvicorn
from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from jwt.algorithms import RSAAlgorithm
from starlette.middleware.sessions import SessionMiddleware


def _required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} 환경변수가 필요합니다.")
    return value


# 세션 서명 키는 Hub가 컨테이너 기동 시 MINIAPP_SESSION_SECRET으로 주입합니다.
# 공개된 기본값으로 대체하면 로그인 세션 쿠키를 위조할 수 있으므로, 값이 없으면
# 즉시 기동을 중단합니다(fail-fast). 로컬 개발은 Hub 앱 설정의 로컬 OIDC .env 블록에서
# 주입되는 값을 사용하세요.
SESSION_SECRET = _required_env("MINIAPP_SESSION_SECRET")
JWT_COOKIE_NAME = os.environ.get("MINIAPP_AUTH_JWT_COOKIE_NAME", "").strip()
JWT_ISSUER = os.environ.get("MINIAPP_AUTH_JWT_ISSUER", "").strip()
JWT_AUDIENCE = os.environ.get("MINIAPP_AUTH_JWT_AUDIENCE", "").strip()
JWT_PUBLIC_JWK = os.environ.get("MINIAPP_AUTH_JWT_PUBLIC_JWK", "").strip()

# 미니앱 콜백은 항상 자기 도메인 안에서만 이동합니다. return_to로 돌아갈 수 있는 곳은
# 같은 origin의 상대 경로이거나 신뢰하는 Hub 셸 origin뿐입니다(오픈 리다이렉트 방지).
_HUB_ORIGINS = {
    urlparse(url).scheme + "://" + urlparse(url).netloc
    for url in (
        os.environ.get("MINIAPP_HUB_URL", "").strip(),
        os.environ.get("MINIAPP_HUB_RUN_URL", "").strip(),
    )
    if urlparse(url).scheme and urlparse(url).netloc
}
# iframe으로 열렸을 때 auto-login 브리지가 향하는 Hub 셸 origin(로컬은 run URL 우선).
_PARENT_ORIGIN = ""
for _candidate in (
    os.environ.get("MINIAPP_HUB_RUN_URL", "").strip(),
    os.environ.get("MINIAPP_HUB_URL", "").strip(),
):
    _parsed = urlparse(_candidate)
    if _parsed.scheme and _parsed.netloc:
        _PARENT_ORIGIN = f"{_parsed.scheme}://{_parsed.netloc}"
        break

mcp = None
if find_spec("mcp_server") is not None:
    from mcp_server import mcp


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    if mcp is None:
        yield
        return
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="MiniApp", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET,
    same_site="lax",
    https_only=os.environ.get("MINIAPP_OIDC_REDIRECT_URI", "").strip().startswith("https://"),
    max_age=60 * 60 * 8,
)


def _oidc_client():
    oauth = OAuth()
    issuer = _required_env("MINIAPP_OIDC_ISSUER").rstrip("/")
    oauth.register(
        name="miniapp_hub",
        server_metadata_url=f"{issuer}/.well-known/openid-configuration",
        client_id=_required_env("MINIAPP_OIDC_CLIENT_ID"),
        client_secret=_required_env("MINIAPP_OIDC_CLIENT_SECRET"),
        client_kwargs={
            "scope": "openid profile email",
            "token_endpoint_auth_method": "client_secret_post",
        },
    )
    return oauth.miniapp_hub


def _safe_return_to(value: str | None) -> str | None:
    """허용된 복귀 경로만 통과시킵니다. 그 외에는 None(→ "/")."""
    candidate = str(value or "").strip()
    if not candidate:
        return None
    # 프로토콜 상대(//host) 및 백슬래시 우회를 차단한 same-origin 상대 경로.
    if candidate.startswith("/") and not candidate.startswith("//") and "\\" not in candidate:
        return candidate
    parsed = urlparse(candidate)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if parsed.scheme in {"http", "https"} and origin in _HUB_ORIGINS:
        return candidate
    return None


def _auth_bridge_script() -> str:
    """iframe으로 열렸고 아직 자체 세션이 없으면 최상위 창에서 OIDC를 시작하도록
    Hub 셸에 auto-login을 요청합니다. 표준 OIDC 흐름을 시작하는 네비게이션 힌트일 뿐,
    브라우저 메시지로 세션을 만들지 않습니다."""
    if not _PARENT_ORIGIN:
        return ""
    parent_origin = json.dumps(_PARENT_ORIGIN)
    return f"""
        <script>
          (function () {{
            if (window.top === window.self) return;
            try {{
              window.parent.postMessage(
                {{ type: "miniapp:auth-required", version: 1, href: "/auth/login" }},
                {parent_origin}
              );
            }} catch (error) {{ /* Hub 셸이 없으면 아래 링크로 직접 로그인 */ }}
          }})();
        </script>
    """


def _shared_jwt_user(request: Request) -> dict | None:
    if not all((JWT_COOKIE_NAME, JWT_ISSUER, JWT_AUDIENCE, JWT_PUBLIC_JWK)):
        return None
    token = request.cookies.get(JWT_COOKIE_NAME, "")
    if not token:
        return None
    try:
        public_jwk = json.loads(JWT_PUBLIC_JWK)
        if not isinstance(public_jwk, dict) or not public_jwk.get("kid"):
            return None
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or header.get("kid") != public_jwk["kid"]:
            return None
        claims = jwt.decode(
            token,
            RSAAlgorithm.from_jwk(json.dumps(public_jwk)),
            algorithms=["RS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            leeway=30,
            options={
                "require": ["aud", "exp", "iat", "iss", "jti", "nbf", "sub"],
                "verify_signature": True,
            },
        )
    except (TypeError, ValueError, jwt.PyJWTError):
        return None
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        return None
    if not isinstance(claims.get("jti"), str) or not claims["jti"]:
        return None
    return claims


def _current_user(request: Request) -> tuple[dict | None, str | None]:
    shared_user = _shared_jwt_user(request)
    if shared_user is not None:
        return shared_user, "shared-jwt"
    session_user = request.session.get("user")
    if isinstance(session_user, dict):
        return session_user, "oidc-session"
    return None, None


def _auth_block(request: Request) -> str:
    user, source = _current_user(request)
    if user is not None:
        name = escape(str(user.get("name") or user.get("email") or "사용자"))
        email = escape(str(user.get("email") or ""))
        if source == "shared-jwt":
            hub_url = escape(os.environ.get("MINIAPP_HUB_URL", "/").strip() or "/")
            logout_block = f"""
              <p>공유 로그인은 Hub에서 전역 로그아웃할 수 있습니다.</p>
              <p><a href="{hub_url}" target="_top">Hub 열기</a></p>
            """
        else:
            logout_block = '<p><a href="/auth/logout">로그아웃</a></p>'
        return f"""
          <p><strong>{name}</strong> 계정으로 로그인되어 있습니다.</p>
          <p>{email}</p>
          {logout_block}
        """
    return f"""
          <p id="login-status">업무를 시작하려면 Hub 계정으로 로그인하세요.</p>
          <p><a href="/auth/login" target="_blank" rel="noreferrer">VibeHub 계정으로 로그인</a></p>
          {_auth_bridge_script()}
    """


def _html_page(body: str, *, title: str = "MiniApp") -> str:
    return f"""
    <html lang="ko">
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <title>{escape(title)}</title>
      </head>
      <body>
        <main>{body}</main>
      </body>
    </html>
    """


def _error_page(message: str, *, status_code: int = 500) -> HTMLResponse:
    return HTMLResponse(
        _html_page(
            f"""
            <h1>로그인 설정을 확인하세요</h1>
            <p>{escape(message)}</p>
            <p><a href="/">첫 화면으로 돌아가기</a></p>
            """,
            title="로그인 설정 오류",
        ),
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return HTMLResponse(
        _html_page(
            """
              <h1>Python FastAPI 미니앱</h1>
              <p>이 템플릿을 바탕으로 업무 화면과 API를 추가하세요.</p>
            """
            + _auth_block(request)
        ),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/auth/login")
async def auth_login(request: Request):
    try:
        client = _oidc_client()
        redirect_uri = _required_env("MINIAPP_OIDC_REDIRECT_URI")
    except RuntimeError as error:
        return _error_page(str(error))
    # 복귀 경로는 authorize로 나가기 전에 미니앱 세션 쿠키에만 저장합니다.
    request.session["return_to"] = _safe_return_to(request.query_params.get("return_to")) or "/"
    return await client.authorize_redirect(request, redirect_uri)


@app.get("/auth/callback")
async def auth_callback(request: Request):
    try:
        client = _oidc_client()
        token = await client.authorize_access_token(request)
        userinfo = token.get("userinfo")
        if not userinfo:
            userinfo = await client.userinfo(token=token)
    except (OAuthError, RuntimeError) as error:
        return _error_page(f"OIDC 로그인 처리 중 문제가 발생했습니다: {error}", status_code=400)

    request.session["user"] = {
        "sub": userinfo.get("sub"),
        "email": userinfo.get("email"),
        "name": userinfo.get("name") or userinfo.get("preferred_username"),
        "picture": userinfo.get("picture"),
        "team": userinfo.get("team"),
        "jobTitle": userinfo.get("jobTitle") or userinfo.get("job_title"),
    }
    return_to = _safe_return_to(request.session.pop("return_to", None)) or "/"
    return RedirectResponse(return_to)


@app.get("/auth/logout")
def auth_logout(request: Request):
    request.session.clear()
    if _shared_jwt_user(request) is not None:
        hub_url = escape(os.environ.get("MINIAPP_HUB_URL", "/").strip() or "/")
        return HTMLResponse(
            _html_page(
                f"""
                  <h1>Hub에서 로그아웃하세요</h1>
                  <p>이 앱은 Hub의 공유 로그인 쿠키를 사용하고 있습니다.</p>
                  <p><a href="{hub_url}" target="_top">Hub 열기</a></p>
                """,
                title="Hub 로그아웃 필요",
            ),
            headers={"Cache-Control": "no-store"},
        )
    return RedirectResponse("/")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/healthz")
def healthz():
    return {"ok": True}


if mcp is not None:
    app.mount("/_vibehub", mcp.streamable_http_app())


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "3000")))
