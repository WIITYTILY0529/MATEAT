"""Supabase(mateat_mock 스키마)의 v3 레시피를 REST API로 읽습니다."""
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


SCHEMA = "mateat_mock"


class RecipeStoreError(Exception):
    """Supabase에서 레시피를 읽을 수 없는 경우."""


def store_config() -> tuple[str, str]:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_KEY", "").strip()
    if not url or not key:
        raise RecipeStoreError("SUPABASE_URL, SUPABASE_KEY를 설정해 주세요.")
    return url, key


def query(table: str, params: str) -> list[dict]:
    """GET /rest/v1/{table}?{params} 결과 행 목록을 반환합니다."""
    url, key = store_config()
    headers = {"apikey": key, "Accept": "application/json", "Accept-Profile": SCHEMA}
    if key.startswith("eyJ"):
        # 예전 형식(JWT)의 anon 키는 Authorization 헤더도 요구합니다.
        headers["Authorization"] = f"Bearer {key}"
    try:
        with urlopen(Request(f"{url}/rest/v1/{table}?{params}", headers=headers), timeout=15) as response:
            rows = json.load(response)
    except HTTPError as error:
        try:
            detail = json.load(error).get("message", "")
        except (ValueError, AttributeError):
            detail = ""
        raise RecipeStoreError(f"Supabase 조회가 실패했습니다 (HTTP {error.code}) {detail}".strip()) from None
    except (URLError, OSError):
        raise RecipeStoreError("Supabase에 연결하지 못했습니다.") from None
    except ValueError:
        raise RecipeStoreError("Supabase 응답 형식을 확인해 주세요.") from None
    if not isinstance(rows, list):
        raise RecipeStoreError("Supabase 응답 형식을 확인해 주세요.")
    return rows


def in_filter(values: list[str]) -> str:
    return quote("in.(" + ",".join(f'"{value}"' for value in values) + ")")


def list_recipes() -> list[dict]:
    """모든 레시피의 v3 원본(추천 목록 화면용)."""
    return [row["original_record"] for row in query("recipes", "select=original_record&order=recipe_id")]
