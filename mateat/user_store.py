"""Supabase Auth 계정과 사용자별 냉장고·선호(mateat_mock.user_*, supabase/user_fridge.sql)."""
import json
import logging
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .recipe_store import SCHEMA, store_config

# 아이디는 Supabase Auth에 '아이디@users.mateat.app' 이메일로 등록합니다(메일은 보내지 않습니다).
EMAIL_DOMAIN = "users.mateat.app"
USERNAME = re.compile(r"[a-z0-9_]{3,20}")
log = logging.getLogger("mateat")


class UserStoreError(Exception):
    """계정·냉장고 저장소 오류. status는 응답할 HTTP 상태입니다."""

    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def check_credentials(username, password):
    if not isinstance(username, str) or not USERNAME.fullmatch(username.strip().lower()):
        raise UserStoreError("아이디는 영문 소문자·숫자·밑줄(_) 3~20자로 입력해 주세요.", 400)
    if not isinstance(password, str) or not 8 <= len(password) <= 72:
        raise UserStoreError("비밀번호는 8~72자로 입력해 주세요.", 400)
    return username.strip().lower(), password


def _post(path, body, token=None):
    url, key = store_config()
    headers = {"apikey": key, "Content-Type": "application/json", "Accept": "application/json",
               "Content-Profile": SCHEMA}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"{url}{path}", data=json.dumps(body, ensure_ascii=False).encode(), headers=headers, method="POST")
    try:
        with urlopen(request, timeout=15) as response:
            raw = response.read()
        return json.loads(raw) if raw else None
    except HTTPError as error:
        try:
            detail = json.load(error)
        except (ValueError, AttributeError):
            detail = {}
        raise _error(error.code, detail if isinstance(detail, dict) else {}) from None
    except (URLError, OSError):
        raise UserStoreError("Supabase에 연결하지 못했습니다.") from None
    except ValueError:
        raise UserStoreError("Supabase 응답 형식을 확인해 주세요.") from None


AUTH_MESSAGES = {
    "invalid_credentials": ("아이디 또는 비밀번호가 맞지 않아요.", 401),
    "user_already_exists": ("이미 사용 중인 아이디예요.", 409),
    "email_exists": ("이미 사용 중인 아이디예요.", 409),
    "weak_password": ("비밀번호가 너무 쉬워요. 더 길거나 복잡하게 정해 주세요.", 400),
    "email_not_confirmed": ("Supabase에서 이메일 확인(Confirm email)을 꺼야 로그인할 수 있어요.", 503),
    "signup_disabled": ("지금은 회원가입을 받지 않아요.", 503),
    "over_request_rate_limit": ("요청이 많아요. 잠시 후 다시 시도해 주세요.", 429),
    "refresh_token_not_found": ("로그인이 만료됐어요. 다시 로그인해 주세요.", 401),
    "refresh_token_already_used": ("로그인이 만료됐어요. 다시 로그인해 주세요.", 401),
    "session_not_found": ("로그인이 만료됐어요. 다시 로그인해 주세요.", 401),
}


def _error(status, detail):
    code = detail.get("error_code") or detail.get("code") or ""
    if code in AUTH_MESSAGES:
        return UserStoreError(*AUTH_MESSAGES[code])
    if detail.get("error") == "invalid_grant":  # 예전 형식의 Auth 오류
        return UserStoreError(*AUTH_MESSAGES["invalid_credentials"])
    if status in (400, 401, 404, 409) and isinstance(detail.get("message"), str) and code.startswith("PT"):
        # DB 함수가 일부러 낸 오류(PT400·PT401·PT409)는 그 문구를 그대로 보여 줍니다.
        return UserStoreError(detail["message"], status)
    if status == 429:
        return UserStoreError(*AUTH_MESSAGES["over_request_rate_limit"])
    if status == 401:
        return UserStoreError("로그인이 만료됐어요. 다시 로그인해 주세요.", 401)
    # 원인을 찾을 수 있게 Supabase 오류 코드(예: email_address_invalid, 23514)를 함께 보여 줍니다.
    log.warning("Supabase 오류 HTTP %s: %s", status, detail)
    return UserStoreError(f"Supabase 요청이 실패했습니다 (HTTP {status}{', ' + str(code) if code else ''}).")


def _session(payload):
    if not isinstance(payload, dict) or not payload.get("access_token"):
        # 이메일 확인이 켜져 있으면 가입 응답에 토큰이 없습니다.
        raise UserStoreError(*AUTH_MESSAGES["email_not_confirmed"])
    metadata = (payload.get("user") or {}).get("user_metadata") or {}
    return {"access": payload["access_token"], "refresh": payload["refresh_token"],
            "new_profile_setup": metadata.get("mateat_new_profile_setup") is True,
            "expires_at": time.time() + int(payload.get("expires_in") or 3600)}


def sign_up(username, password):
    username, password = check_credentials(username, password)
    return _session(_post("/auth/v1/signup", {"email": f"{username}@{EMAIL_DOMAIN}", "password": password,
                                             "data": {"mateat_new_profile_setup": True}}))


def sign_in(username, password):
    username, password = check_credentials(username, password)
    return _session(_post("/auth/v1/token?grant_type=password",
                          {"email": f"{username}@{EMAIL_DOMAIN}", "password": password}))


def refresh(refresh_token):
    return _session(_post("/auth/v1/token?grant_type=refresh_token", {"refresh_token": refresh_token}))


def sign_out(auth):
    try:
        _post("/auth/v1/logout", {}, auth["access"])
    except UserStoreError:
        pass  # 이미 만료된 토큰이어도 앱에서는 로그아웃합니다.


def rpc(auth, name, args):
    return _post(f"/rest/v1/rpc/{name}", args, auth["access"])


def preference_list(value, label):
    if not isinstance(value, list) or len(value) > 20 or not all(
        isinstance(item, str) and 1 <= len(item.strip()) <= 30 for item in value
    ):
        raise UserStoreError(f"{label}은(는) 30자 이내 항목 20개까지 입력해 주세요.", 400)
    return list(dict.fromkeys(item.strip() for item in value))
