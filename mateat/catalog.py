"""레시피 카탈로그: 로딩, 검색, 재료 정규화, 대체재 조회."""
import json
from pathlib import Path
from contextlib import contextmanager
from contextvars import ContextVar

from .preferences import cuisine_score
from .recipe_store import (RecipeStoreError, list_chat_summaries, list_home_recipes, list_recipe,
                           list_recipe_records, list_recipe_titles, list_recipes)

from .tools import SEARCH_FIELDS, validate_tool_args

import logging

log = logging.getLogger("mateat")

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_catalog = ContextVar("recipe_catalog")


@contextmanager
def recipe_catalog(*, home=False, recipe_id=None, chat=False):
    # 같은 요청의 검색, 상세 조회, 재고 비교에서 조회한 레시피를 재사용합니다.
    if chat:
        rows = ChatCatalog()
    elif home:
        rows = index_recipes(list_home_recipes())
    elif recipe_id is not None:
        rows = index_recipes(list_recipe(recipe_id))
    else:
        rows = index_recipes(list_recipes())
    token = _catalog.set(rows)
    try:
        yield
    finally:
        _catalog.reset(token)


def index_recipes(recipes):
    rows = {}
    for recipe in recipes:
        recipe_id = recipe.get("recipe_id") if isinstance(recipe, dict) else None
        if not isinstance(recipe_id, str) or not recipe_id or recipe_id in rows:
            raise RecipeStoreError("Supabase 레시피 ID가 없거나 중복됐습니다.")
        rows[recipe_id] = recipe
    return rows


class ChatCatalog:
    """한 채팅 요청 안에서 검색용 행과 조리카드용 원본을 각각 재사용합니다."""

    def __init__(self):
        self._titles = None
        self._all = None
        self._summaries = {}
        self._records = {}

    def titles(self):
        if self._titles is None:
            self._titles = index_recipes(list_recipe_titles())
        return self._titles.values()

    def values(self):
        if self._all is None:
            self._all = index_recipes(list_chat_summaries())
            self._summaries.update(self._all)
        return self._all.values()

    def matching(self, dish):
        if not dish:
            return self.values()
        ids = [row["recipe_id"] for row in self.titles() if dish_matches(row, dish)]
        self.load_summaries(ids)
        return [self._summaries[rid] for rid in ids if rid in self._summaries]

    def load_summaries(self, ids):
        if self._all is not None:
            return
        missing = [rid for rid in ids if rid not in self._summaries]
        if missing:
            self._summaries.update(index_recipes(list_chat_summaries(missing)))

    def load_records(self, ids):
        missing = list(dict.fromkeys(rid for rid in ids if rid not in self._records))
        if missing:
            self._records.update(index_recipes(list_recipe_records(missing)))
            for rid in missing:
                self._records.setdefault(rid, None)

    def record(self, rid):
        self.load_records((rid,))
        row = self._records[rid]
        if row is None:
            raise KeyError(rid)
        return row

    def __getitem__(self, rid):
        if rid in self._summaries:
            return self._summaries[rid]
        return self.record(rid)

    def __contains__(self, rid):
        try:
            self[rid]
        except KeyError:
            return False
        return True


def has_recipe(recipe_id):
    return isinstance(recipe_id, str) and recipe_id in _catalog.get()


rules = json.loads((ASSETS_DIR / "catalog_rules.json").read_text(encoding="utf-8"))
SYNONYMS = rules.get("synonyms", {})
FAMILIES = rules.get("ingredient_families", {})
MENU_GROUPS = tuple(rules.get("menu_groups", ()))
DISH_SUFFIXES = tuple(rules.get("dish_query_suffixes", ()))
CONDITION_WORDS = tuple(rules.get("dish_name_condition_words", ()))
GENERIC_DISH_WORDS = tuple(rules.get("generic_dish_words", ()))


def normalize(value):
    return "".join(value.casefold().split())


CATEGORY_ALIASES = {normalize(k): set(v) for k, v in rules.get("category_aliases", {}).items()
                    if not k.startswith("_")}
FILLER_WORDS = {normalize(w) for w in rules.get("dish_name_filler_words", ())}
MEAL_WORDS = {normalize(w) for w in rules.get("meal_words", ())}


_OMITTED = object()


def search_recipes(include_ingredients=_OMITTED, exclude_ingredients=_OMITTED, dish_name=None,
                   max_minutes=None, cooking_tools=_OMITTED, *, preferences=None, favorites=()):
    include_ingredients = [] if include_ingredients is _OMITTED else include_ingredients
    exclude_ingredients = [] if exclude_ingredients is _OMITTED else exclude_ingredients
    cooking_tools = [] if cooking_tools is _OMITTED else cooking_tools
    validate_tool_args("search_recipes", {
        "include_ingredients": include_ingredients,
        "exclude_ingredients": exclude_ingredients,
        "dish_name": dish_name,
        "max_minutes": max_minutes,
        "cooking_tools": cooking_tools,
    }, SEARCH_FIELDS)
    matches = _search(include_ingredients, exclude_ingredients, dish_name)
    if max_minutes is not None or cooking_tools:
        matches = [row for row in matches if fits_time(row, max_minutes) and fits_tools(row, cooking_tools)]
        # 시간이 확인된 레시피를 먼저, 짧은 순으로 보여 주고 시간 미확인 레시피는 뒤로 보냅니다.
        matches.sort(key=lambda row: (not row["time_known"], row["minutes"] or 0))
    if preferences or favorites:
        # 시간 제한을 준 경우 조리 시간이 확인된 후보를 우선합니다.
        matches.sort(key=lambda row: (max_minutes is not None and not row["time_known"],
                                      -cuisine_score(row["cuisine"], preferences),
                                      row["recipe_id"] not in favorites))
    return matches


def _search(include_ingredients, exclude_ingredients, dish_name):
    required = {exclusion_key(name) for name in include_ingredients}
    excluded = {exclusion_key(name) for name in exclude_ingredients}
    dish = normalize(dish_name or "")
    if strip_suffixes(dish) in MEAL_WORDS:
        # '점심', '저녁'은 메뉴 이름이 아니라 끼니라서 메뉴 조건 없이 찾습니다.
        log.info("dish_name 끼니 표현 무시: %r", dish_name)
        dish = ""
    check_dish_name(dish_name, dish)
    matches = _match_recipes(required, excluded, dish)
    if not matches and dish:
        # 모델이 '김치찌개 레시피 찾아줘'처럼 요청 문장을 그대로 넘긴 경우에만 말꼬리를 정리해 다시 찾습니다.
        trimmed = strip_suffixes(dish)
        if trimmed != dish:
            log.info("dish_name 말꼬리 정리: %r → %r", dish_name, trimmed)
            matches = _match_recipes(required, excluded, trimmed)
    return matches


def check_dish_name(dish_name, dish):
    """dish_name에 메뉴 이름 대신 조건 문장이 들어오면 모델이 고칠 수 있게 이유를 알려 줍니다."""
    if not dish:
        return
    if any(normalize(word) in dish for word in CONDITION_WORDS):
        raise ValueError(
            f"dish_name={dish_name!r}에 재료 조건이 들어 있습니다. 빼야 할 재료는 exclude_ingredients에, "
            "꼭 넣을 재료는 include_ingredients에 넣고, 특정 메뉴가 없으면 dish_name은 null로 다시 호출하세요.")
    if strip_suffixes(dish) in {normalize(word) for word in GENERIC_DISH_WORDS}:
        raise ValueError(
            f"dish_name={dish_name!r}는 메뉴 이름이 아닙니다. 특정 메뉴가 없는 추천이면 dish_name을 null로 다시 호출하세요.")


def strip_suffixes(dish):
    changed = True
    while changed:
        changed = False
        for suffix in DISH_SUFFIXES:
            suffix = normalize(suffix)
            if dish.endswith(suffix) and dish != suffix:
                dish = dish.removesuffix(suffix)
                changed = True
    return dish


def _match_recipes(required, excluded, dish):
    matches = []
    catalog = _catalog.get()
    recipes = catalog.matching(dish) if isinstance(catalog, ChatCatalog) else catalog.values()
    for recipe in recipes:
        ingredients = {
            exclusion_key(item["normalized_name"])
            for item in recipe["ingredients"]
            if item.get("normalized_name")
        }
        if required <= ingredients and not excluded & exclusion_names(recipe) and dish_matches(recipe, dish):
            minutes, known = recipe_minutes(recipe)
            matches.append({
                "recipe_id": recipe["recipe_id"],
                "recipe_name": recipe["recipe_name"],
                "recipe_summary": recipe.get("recipe_summary"),
                "cuisine": recipe.get("cuisine"),
                "minutes": minutes,
                "time_known": known,
                "heat_tools": [sorted(alts) for alts in heat_tools(recipe)],
                "source": recipe.get("source") or {},
            })
    return matches


HEAT_WORDS = tuple(rules.get("heat_tools", {}).get("words", ()))


def recipe_minutes(recipe):
    """(분, 원문에 총 조리 시간이 있는지). 총 시간이 없으면 단계별 시간의 합을 최소 시간으로 씁니다."""
    time_info = recipe.get("time") or {}
    if time_info.get("total_minutes") is not None:
        return time_info["total_minutes"], True
    steps = time_info.get("timed_steps") or []
    lower = sum(step.get("minutes_min") or 0 for step in steps)
    return (lower or None), False


def recipe_time(recipe):
    minutes, known = recipe_minutes(recipe)
    return {"raw": (recipe.get("time") or {}).get("raw"), "minutes": minutes, "time_known": known}


def fits_time(row, max_minutes):
    # 원문 시간이 상한을 넘거나, 시간 미확인이어도 단계 시간 합이 이미 상한을 넘으면 뺍니다.
    return max_minutes is None or row["minutes"] is None or row["minutes"] <= max_minutes


def heat_tools(recipe):
    """필수 가열 도구마다 대체 가능한 도구 단어 집합. 예: '에어프라이어 또는 오븐' → {에어프라이어, 오븐}."""
    needed = []
    for tool in recipe.get("cooking_tools") or []:
        if tool.get("required") is False:
            continue
        found = {word for word in HEAT_WORDS if word in tool["name"]}
        if "전기밥솥" in found:
            found.discard("밥솥")
        if found:
            needed.append(found)
    return needed


def fits_tools(row, cooking_tools):
    if not cooking_tools:
        return True
    allowed = {normalize(t) for t in cooking_tools}
    def ok(word):
        word = normalize(word)
        return any(word in a or a in word for a in allowed)
    return all(any(ok(word) for word in alternatives) for alternatives in row["heat_tools"])


def dish_matches(recipe, dish):
    """등록된 분류어로 검색하면 분류만 비교하고, 메뉴명으로 검색하면 이름·별칭을 비교합니다."""
    categories = CATEGORY_ALIASES.get(strip_suffixes(dish))
    if categories is not None:
        return recipe.get("category") in categories
    names = [recipe["recipe_name"], *(recipe.get("aliases") or [])]
    return any(dish in normalize(name) for name in names)


def split_dish_name(dish_name):
    """'두부 국', '김치 들어간 찌개'처럼 재료와 메뉴가 섞인 dish_name을 (재료 목록, 남은 메뉴 이름)으로 나눕니다.

    재료가 없으면 ([], dish_name)을 그대로 돌려줍니다. '두부 안 들어간 국' 같은 부정 표현은 나누지 않고
    check_dish_name이 거부하도록 둡니다.
    """
    if not dish_name or any(normalize(w) in normalize(dish_name) for w in CONDITION_WORDS):
        return [], dish_name
    tokens = dish_name.split()
    catalog = _catalog.get()
    titles = catalog.titles() if isinstance(catalog, ChatCatalog) else catalog.values()
    if len(tokens) > 1 and any(dish_matches(recipe, normalize(dish_name)) for recipe in titles):
        return [], dish_name  # '돼지고기 김치찌개'처럼 그대로 검색되는 메뉴 이름은 나누지 않습니다.
    keys = [exclusion_key(strip_suffixes(normalize(token))) for token in tokens]
    ingredient_candidates = set(keys) - CATEGORY_ALIASES.keys()
    for recipe in titles:
        if not ingredient_candidates:
            break
        ingredient_candidates.difference_update(menu_names(recipe))
    if not ingredient_candidates:
        return [], dish_name
    ingredient_keys = {exclusion_key(item.get("normalized_name") or item["name"])
                       for recipe in catalog.values() for item in recipe["ingredients"]}
    ingredients, rest = [], []
    for token, key in zip(tokens, keys):
        if key in ingredient_keys and key in ingredient_candidates:
            ingredients.append(token.strip())
        elif normalize(token) not in FILLER_WORDS:
            rest.append(token)
    if not ingredients:
        return [], dish_name
    return ingredients, (" ".join(rest) or None)


def get_recipe(recipe_id):
    return _catalog.get()[recipe_id]


def load_recipe_records(ids):
    catalog = _catalog.get(None)
    if isinstance(catalog, ChatCatalog):
        catalog.load_records(ids)


def load_recipe_summaries(ids):
    catalog = _catalog.get(None)
    if isinstance(catalog, ChatCatalog):
        catalog.load_summaries(ids)


def get_recipe_record(recipe_id):
    catalog = _catalog.get()
    return catalog.record(recipe_id) if isinstance(catalog, ChatCatalog) else catalog[recipe_id]


def exclusion_key(name):
    key = normalize(name)
    return normalize(SYNONYMS.get(key, key))


def base_names(recipe):
    """레시피 재료명(원래 이름·정규화 이름)과 계열 이름(계란흰자→계란). 재료 겹침 점수에 씁니다."""
    names = {exclusion_key(item[key]) for item in recipe["ingredients"]
             for key in ("name", "normalized_name") if item.get(key)}
    for family, members in FAMILIES.items():
        if names & {normalize(member) for member in members}:
            names.add(exclusion_key(family))
    return names


def exclusion_names(recipe):
    """제외 판정용 이름: base_names에 두 글자 이상 뒷부분을 더합니다.

    한국어 재료명은 상위 이름이 뒤에 붙는 경우가 많아(새송이버섯→버섯, 진간장→간장, 돼지고기→고기)
    '버섯 빼줘'가 새송이버섯·표고버섯 레시피도 거르게 합니다.
    """
    names = base_names(recipe)
    return names | {name[i:] for name in names for i in range(1, len(name) - 1)}


def lookup_substitution(recipe_id, ingredient):
    recipe = get_recipe_record(recipe_id)
    key = exclusion_key(ingredient)
    names = {key}
    for item in recipe["ingredients"]:
        item_names = {exclusion_key(item.get("normalized_name") or item["name"]),
                      exclusion_key(item["name"])}
        if key in item_names or ingredient.strip() in item["name"].split():
            names.update(item_names)

    entries = []
    for entry in recipe.get("substitutions") or []:
        original = exclusion_key(entry["original_ingredient"])
        if original in names or any(
            original.startswith(name) and original[len(name):len(name) + 1].isdigit()
            for name in names
        ):
            entries.append(entry)
    return {
        "recipe_id": recipe_id,
        "recipe_name": recipe["recipe_name"],
        "ingredient": ingredient,
        "substitutions": entries,
        "source": recipe.get("source") or {},
    }


def menu_names(recipe):
    names = {normalize(name) for name in [recipe["recipe_name"], *(recipe.get("aliases") or [])]}
    # 메뉴 그룹은 catalog_rules.json의 대표 요리명으로 변형 제목을 묶습니다.
    groups = {normalize(group) for group in MENU_GROUPS}
    return names | {group for group in groups if any(group in name for name in names)}


def resolve_substitution(recipe_id, ingredient, exclude_ingredients=(), *, recipe_allowed=None, substitute_allowed=None):
    selected = get_recipe(recipe_id)
    result = lookup_substitution(recipe_id, ingredient)
    excluded = {exclusion_key(name) for name in exclude_ingredients}
    def allowed_entries(entries):
        allowed = []
        for entry in entries:
            options = [s for s in entry["substitutes"]
                       if exclusion_key(s) not in excluded and (substitute_allowed is None or substitute_allowed(s))]
            if options:
                allowed.append({**entry, "substitutes": options})
        return allowed

    result["substitutions"] = allowed_entries(result["substitutions"])
    result["alternatives"] = []
    if result["substitutions"]:
        return result

    keys = {exclusion_key(ingredient)}
    for item in selected["ingredients"]:
        pair = {exclusion_key(item.get("normalized_name") or item["name"]), exclusion_key(item["name"])}
        if pair & keys or ingredient.strip() in item["name"].split():
            keys.update(pair)
    dish = menu_names(selected)
    similar = []
    free = []
    selected_names = exclusion_names(selected)
    catalog = _catalog.get()
    if isinstance(catalog, ChatCatalog):
        load_recipe_records([row['recipe_id'] for row in catalog.titles() if dish & menu_names(row)])
    for other in _catalog.get().values():
        names = exclusion_names(other)
        if other["recipe_id"] == recipe_id or names & excluded:
            continue
        if recipe_allowed is not None and not recipe_allowed(other):
            continue
        same = bool(dish & menu_names(other))
        card = {k: other.get(k) for k in ("recipe_id", "recipe_name", "recipe_summary", "source")}
        if same:
            for key in sorted(keys):
                entries = allowed_entries(lookup_substitution(other["recipe_id"], key)["substitutions"])
                if entries:
                    similar.append({**card, "substitutions": entries})
                    break
        if not keys & names:
            free.append((same, other["category"] == selected["category"],
                         len(base_names(other) & base_names(selected)), card))
    if similar:
        result.update(kind="same_menu", alternatives=similar)
    else:
        free.sort(key=lambda row: row[:3], reverse=True)
        result.update(kind="without", alternatives=[row[3] for row in free[:3]])
    return result


def substitution_answer(data):
    ingredient = data["ingredient"]
    if data["substitutions"]:
        options = [s for entry in data["substitutions"] for s in entry["substitutes"]]
        return f'{data["recipe_name"]} 원문에서 안내하는 {ingredient} 대체재는 {", ".join(options)}입니다.'
    if data["kind"] == "same_menu":
        return f"선택한 원문에는 {ingredient} 대체 안내가 없습니다. 같은 메뉴의 다른 원문에서 대체재를 찾았습니다."
    if data["alternatives"]:
        return f"같은 메뉴에서도 {ingredient} 대체 안내를 찾지 못했습니다. 재료 목록에 {ingredient}이(가) 없는 레시피를 제안합니다."
    return f"{ingredient} 대체 안내와 해당 재료 없이 만드는 다른 레시피를 모두 찾지 못했습니다."


def resolve_recipe_id(value):
    """recipe_id, 또는 레시피 이름·별칭과 정확히 같은 값을 recipe_id로 바꿉니다. 없으면 None."""
    if has_recipe(value):
        return value
    key = normalize(value or "")
    catalog = _catalog.get()
    titles = catalog.titles() if isinstance(catalog, ChatCatalog) else catalog.values()
    for recipe in titles:
        if key in {normalize(n) for n in [recipe["recipe_name"], *(recipe.get("aliases") or [])]}:
            return recipe["recipe_id"]
    return None


def recipe_details(recipe_id):
    """get_recipe_details 도구: 비교·설명에 필요한 원문 정보만 추립니다."""
    resolved = resolve_recipe_id(recipe_id)
    if resolved is None:
        raise ValueError(f"등록되지 않은 recipe_id입니다 ({recipe_id}). 검색 결과의 ID를 사용하세요.")
    if resolved != recipe_id:
        log.warning("인자 보정 get_recipe_details: %r → %s", recipe_id, resolved)
    recipe_id = resolved
    recipe = get_recipe_record(recipe_id)
    return {
        "recipe_id": recipe_id,
        "recipe_name": recipe["recipe_name"],
        "category": recipe.get("category"),
        "servings": recipe.get("servings"),
        "time": recipe_time(recipe),
        "ingredients": [{"name": i["name"], "amount": i.get("amount_raw"), "optional": bool(i.get("optional"))}
                        for i in recipe["ingredients"]],
        "cooking_tools": recipe.get("cooking_tools") or [],
        "steps": [{"order": s["order"], "phase": s.get("phase"), "text": s["text"]}
                  for s in sorted(recipe["steps"], key=lambda s: s["order"])],
        "source": recipe.get("source") or {},
    }
