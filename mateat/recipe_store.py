"""Supabase(mateat_mock 스키마)의 v3 레시피를 REST API로 읽습니다."""
import json
import logging
import os
import time
from concurrent.futures import Future
from functools import lru_cache
from threading import Lock, Thread
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


SCHEMA = "mateat_mock"
log = logging.getLogger("mateat")


class RecipeStoreError(Exception):
    """Supabase에서 레시피를 읽을 수 없는 경우."""


class RecipeTableUnavailable(RecipeStoreError):
    """배포 전후에 Data API에서 전용 테이블을 아직 찾을 수 없는 경우."""


def store_config() -> tuple[str, str]:
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/").removesuffix("/rest/v1")
    key = os.environ.get("SUPABASE_KEY", "").strip()
    if not url or not key:
        raise RecipeStoreError("SUPABASE_URL, SUPABASE_KEY를 설정해 주세요.")
    return url, key


def query(table: str, params: str, *, timeout: float = 15) -> list[dict]:
    """GET /rest/v1/{table}?{params} 결과 행 목록을 반환합니다."""
    url, key = store_config()
    headers = {"apikey": key, "Accept": "application/json", "Accept-Profile": SCHEMA}
    if key.startswith("eyJ"):
        # 예전 형식(JWT)의 anon 키는 Authorization 헤더도 요구합니다.
        headers["Authorization"] = f"Bearer {key}"
    try:
        with urlopen(Request(f"{url}/rest/v1/{table}?{params}", headers=headers), timeout=timeout) as response:
            rows = json.load(response)
    except HTTPError as error:
        try:
            info = json.load(error)
            detail, code = info.get("message", ""), info.get("code")
        except (ValueError, AttributeError):
            detail, code = "", None
        kind = RecipeTableUnavailable if error.code == 404 and code in {"PGRST205", "42P01"} else RecipeStoreError
        raise kind(f"Supabase 조회가 실패했습니다 (HTTP {error.code}) {detail}".strip()) from None
    except (URLError, OSError):
        raise RecipeStoreError("Supabase에 연결하지 못했습니다.") from None
    except ValueError:
        raise RecipeStoreError("Supabase 응답 형식을 확인해 주세요.") from None
    if not isinstance(rows, list):
        raise RecipeStoreError("Supabase 응답 형식을 확인해 주세요.")
    return rows


def in_filter(values) -> str:
    escaped = [value.replace('\\', '\\\\').replace('"', '\\"') for value in values]
    quoted = ",".join(f'"{value}"' for value in escaped)
    return quote(f"in.({quoted})", safe="")


def normalize(value: str) -> str:
    return "".join(value.split()).casefold()


def recipe_index() -> list[dict]:
    """모든 레시피의 ID, 요리명, 별칭."""
    return query("recipes", "select=recipe_id,recipe_name,aliases:original_record->aliases&order=recipe_id")


def recipe_names(row: dict) -> list[str]:
    return [name for name in [row["recipe_name"], *(row.get("aliases") or [])] if isinstance(name, str)]


def find_recipes(recipe_name: str) -> list[dict]:
    """요리명이나 별칭이 같은 레시피를 반환합니다. 없으면 이름에 검색어가 들어간 레시피를 반환합니다."""
    key = normalize(recipe_name)
    if not key:
        return []
    index = recipe_index()
    ids = [row["recipe_id"] for row in index if key in map(normalize, recipe_names(row))]
    if not ids:
        ids = [row["recipe_id"] for row in index
               if any(key in normalize(name) for name in recipe_names(row))]
    if not ids:
        return []
    rows = query("recipes", f"select=original_record&order=recipe_id&recipe_id={in_filter(ids)}")
    return [row["original_record"] for row in rows]


CACHE_SECONDS = 60
_cache = {}
HOME_FIELDS = ("recipe_name", "aliases", "recipe_summary", "category", "cuisine", "time",
               "servings", "difficulty", "engagement", "ingredients", "source")
HOME_SELECT = "recipe_id," + ",".join(f"{field}:original_record->{field}" for field in HOME_FIELDS)
CHAT_SELECT = HOME_SELECT + ",cooking_tools:original_record->cooking_tools"
TITLE_SELECT = "recipe_id,recipe_name:original_record->>recipe_name,aliases:original_record->aliases,category:original_record->category"


CATALOG_SECONDS = 600  # 전체 목록은 자주 바뀌지 않고, 처음부터 다시 읽는 데 수십 초가 걸립니다.
_fetch_locks, _fetch_locks_guard = {}, Lock()


def query_all(table: str, select: str, key: str, *, page_size: int = 200) -> list[dict]:
    """키 순서로 가져온 데이터를 10분 동안 재사용합니다.

    만료되면 이전 목록을 바로 돌려주고 뒤에서 한 번만 새로 읽습니다. 처음 읽을 때는 동시 요청이 한 번의 조회를 함께 기다립니다.
    """
    cache_key = (table, select, key)
    saved = _cache.get(cache_key)
    if saved and time.monotonic() - saved[0] < CATALOG_SECONDS:
        return saved[1]
    with _fetch_locks_guard:
        lock = _fetch_locks.setdefault(cache_key, Lock())

    def fetch():
        rows = fetch_pages(table, select, key, page_size=page_size)
        _cache[cache_key] = (time.monotonic(), rows)
        return rows

    if saved:
        if lock.acquire(blocking=False):
            def refresh():
                try:
                    fetch()
                except Exception as error:
                    log.warning("%s 목록 갱신 실패 (%s)", table, type(error).__name__)
                finally:
                    lock.release()
            try:
                Thread(target=refresh, daemon=True, name=f"refresh-{table}").start()
            except RuntimeError:
                lock.release()
        return saved[1]
    with lock:
        saved = _cache.get(cache_key)
        return saved[1] if saved else fetch()


def fetch_pages(table: str, select: str, key: str, *, page_size: int) -> list[dict]:
    rows = []
    while True:
        after = f"&{key}=gt.{quote(rows[-1][key], safe='')}" if rows else ""
        page = query(table, f"select={quote(select, safe=',:')}&order={key}&limit={page_size}{after}")
        if not page:
            return rows
        rows.extend(page)


def list_recipes() -> list[dict]:
    """검색과 조리 도구에 사용하는 레시피 원본."""
    return [row.get("original_record") for row in query_all("recipes", "recipe_id,original_record", "recipe_id")]


def fetch_home_recipes() -> list[dict]:
    try:
        rows = fetch_pages("home_recommendation_recipes", "recipe_id,recipe", "recipe_id", page_size=1000)
    except RecipeTableUnavailable:
        return fetch_pages("recipes", HOME_SELECT, "recipe_id", page_size=500)
    return [{**row["recipe"], "recipe_id": row["recipe_id"]} for row in rows]


class HomeRecipeCache:
    """추천 후보를 공유하고, 만료된 목록은 갱신이 끝날 때까지 잠깐 재사용합니다."""

    MAX_AGE = 300
    RETRY_DELAY = 15

    def __init__(self):
        self.lock = Lock()
        self.snapshot = None
        self.pending = None
        self.retry_after = 0

    def read(self):
        with self.lock:
            now = time.monotonic()
            saved = self.snapshot
            if saved and now - saved[0] < CACHE_SECONDS:
                return saved[1]
            stale = saved is not None and now - saved[0] < self.MAX_AGE
            pending = self.pending
            start = pending is None and (not stale or now >= self.retry_after)
            if start:
                pending = self.pending = Future()

        if stale:
            if start:
                try:
                    Thread(target=self.refresh, args=(pending,), daemon=True, name="home-recipe-refresh").start()
                except RuntimeError as error:
                    self.failed(pending, RecipeStoreError(str(error)))
            return saved[1]

        if start:
            self.refresh(pending)
        return pending.result()

    def failed(self, pending, error):
        with self.lock:
            self.retry_after = time.monotonic() + self.RETRY_DELAY
            self.pending = None
            pending.set_exception(error)
        log.warning("홈 레시피 갱신 실패 (%s)", type(error).__name__)

    def refresh(self, pending):
        try:
            recipes = fetch_home_recipes()
        except Exception as error:
            self.failed(pending, error)
            return
        with self.lock:
            self.snapshot = (time.monotonic(), recipes)
            self.retry_after = 0
            self.pending = None
            pending.set_result(recipes)


_home_cache = HomeRecipeCache()


def list_home_recipes() -> list[dict]:
    return _home_cache.read()


def list_recipe_titles() -> list[dict]:
    return query_all("recipes", TITLE_SELECT, "recipe_id", page_size=1000)


@lru_cache(maxsize=128)
def query_recipe_batch(select, ids, cache_window):
    # The current time bucket bounds how long a repeated search reuses these public recipe rows.
    params = f"select={quote(select, safe=',:')}&order=recipe_id&recipe_id={in_filter(ids)}"
    return query("recipes", params)


def recipes_by_id(ids, select):
    ids = sorted(set(ids))
    cache_window = int(time.monotonic() // CACHE_SECONDS)
    rows = []
    for start in range(0, len(ids), 50):
        batch = tuple(ids[start:start + 50])
        rows.extend(query_recipe_batch(select, batch, cache_window))
    return rows


def list_chat_summaries(ids=None) -> list[dict]:
    if ids is None:
        return query_all("recipes", CHAT_SELECT, "recipe_id", page_size=500)
    return recipes_by_id(ids, CHAT_SELECT)


def list_recipe_records(ids) -> list[dict]:
    return [row.get("original_record") for row in recipes_by_id(ids, "original_record")]


def recipe_blogger_citations(ids) -> dict[str, int]:
    """현재 카드에 표시할 블로거 AI 인용수를 한 번에 읽습니다."""
    ids = sorted(set(ids))
    if not ids:
        return {}
    params = f"select=recipe_id,ai_briefing_citation_count&recipe_id={in_filter(ids)}"
    rows = query("recipe_blogger_citations", params, timeout=2.5)
    counts = {}
    for row in rows:
        count = row.get("ai_briefing_citation_count")
        if type(count) is int and count >= 0:
            counts[row["recipe_id"]] = count
    return counts


@lru_cache(maxsize=128)
def time_display_batch(ids, cache_window):
    return query('recipe_time_display', f'select=recipe_id,estimate&order=recipe_id&recipe_id={in_filter(ids)}')


def recipe_time_displays(ids) -> dict[str, dict]:
    """Fetch only visible cards; do not download all estimation evidence for every list."""
    wanted = sorted(set(ids))
    rows = []
    for start in range(0, len(wanted), 50):
        rows.extend(time_display_batch(tuple(wanted[start:start+50]), int(time.monotonic()//CACHE_SECONDS)))
    return {r['recipe_id']:r['estimate'] for r in rows if r['recipe_id'] in wanted and isinstance(r.get('estimate'),dict)}


def browse_categories():
    return {r['recipe_id']: r for r in query_all('recipe_browse_categories','recipe_id,cuisine_code,dish_type_code,estimated_cooking_min,estimated_cooking_max','recipe_id',page_size=1000)}


def list_recipe(recipe_id: str) -> list[dict]:
    """선택된 레시피 하나의 원본을 읽습니다."""
    if not recipe_id:
        return []
    rows = query("recipes", f"select=original_record&recipe_id=eq.{quote(recipe_id, safe='')}")
    return [row.get("original_record") for row in rows]


def recipe_vocabulary() -> tuple[list[str], list[str]]:
    names = list(dict.fromkeys(name for row in recipe_index() for name in recipe_names(row)))
    ingredients = [row["canonical_name"] for row in query("ingredients", "select=canonical_name&order=canonical_name")]
    return names, ingredients


def recipe_count() -> int:
    return len(recipe_index())


def excluded_ingredients(recipe: dict, exclusions: list[str]) -> list[str]:
    """재료의 원문명 또는 표준명이 제외 조건과 일치하는 항목을 찾습니다."""
    names = {normalize(name) for item in recipe["ingredients"]
             for name in (item.get("name"), item.get("normalized_name")) if name}
    return [item for item in exclusions if normalize(item) in names]


def main():
    name = input("찾을 요리 이름: ").strip()
    try:
        results = find_recipes(name)
    except RecipeStoreError as error:
        print(error)
    else:
        print(json.dumps(results, ensure_ascii=False, indent=2) if results else "저장된 레시피를 찾지 못했습니다.")


if __name__ == "__main__":
    main()
