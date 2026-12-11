"""레시피 카탈로그: 로딩, 검색, 재료 정규화, 대체재 조회."""
import json
import re
from dataclasses import dataclass
from pathlib import Path
from contextlib import contextmanager
from functools import lru_cache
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
def recipe_catalog(*, home=False, recipe_id=None, recipe_ids=None, chat=False):
    # 같은 요청의 검색, 상세 조회, 재고 비교에서 조회한 레시피를 재사용합니다.
    if chat:
        rows = ChatCatalog()
    elif recipe_ids is not None:
        rows = index_recipes(list_recipe_records(recipe_ids)) if recipe_ids else {}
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


@lru_cache(maxsize=8192)
def exclusion_key(name):
    # 같은 재료 이름을 요청마다 수십만 번 정리하므로 결과를 기억합니다(동의어 표는 시작할 때 한 번 읽고 바뀌지 않습니다).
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


ingredient_dictionary = json.loads((ASSETS_DIR / "ingredient_dictionary.json").read_text(encoding="utf-8"))
INGREDIENT_ALIASES = {normalize(name): tuple(aliases) for name, aliases in ingredient_dictionary["aliases"].items()}
SUBSTITUTION_ALIASES = {normalize(alias): key for key, aliases in INGREDIENT_ALIASES.items() for alias in aliases}
EXCLUSION_FAMILIES = {family: set(members) for family, members in ingredient_dictionary["exclusion_families"].items()}
INGREDIENT_PARTS = re.compile(r"\s*(?:또는|혹은|/|,|·|및)\s*")
IDENTITY_PREFIXES = re.compile(r"^(?:국산|국내산|유기농|무농약|저염|저나트륨|프리미엄)+")
COOKING_RULE_DATA = json.loads((ASSETS_DIR / "cooking_substitution_rules.json").read_text(encoding="utf-8"))
KNOWN_SUBSTITUTION_NAMES = set(INGREDIENT_ALIASES) | set(SUBSTITUTION_ALIASES) | {
    normalize(name) for rule in COOKING_RULE_DATA for name in rule["ingredients"]
} | {"명란", "명란젓", "양배추", "고추장", "두부", "연두부", "순두부", "간장"}


def substitution_key(name):
    key = normalize(name)
    # 긴 복합 이름을 먼저 보존하고, 공백으로 분리된 상품명과 확인된 수식어를 정리합니다.
    if key not in KNOWN_SUBSTITUTION_NAMES:
        tail = normalize(name.split()[-1]) if name.split() else key
        if tail in KNOWN_SUBSTITUTION_NAMES:
            key = tail
    key = IDENTITY_PREFIXES.sub("", key)
    if key in ("명란젓", "명란"):
        return "명란젓"
    return SUBSTITUTION_ALIASES.get(key, exclusion_key(key))


def same_substitution_ingredient(candidate, targets):
    key = substitution_key(candidate)
    return key in targets


def substitution_names(recipe):
    names = exclusion_names(recipe)
    names.update(substitution_key(part) for item in recipe["ingredients"] for field in ("name", "normalized_name")
                 if (value := item.get(field)) for part in INGREDIENT_PARTS.split(value) if part)
    names.update(family for family, members in EXCLUSION_FAMILIES.items() if members & names)
    return names


@dataclass(frozen=True)
class CookingRule:
    purpose: str
    targets: frozenset
    candidates: tuple
    roles: frozenset
    step_pattern: re.Pattern
    block_pattern: re.Pattern | None
    reason: str
    preserve_butter_flavor: bool


FRIDGE_SUBSTITUTION_RULES = [
    CookingRule(
        purpose=rule["purpose"],
        targets=frozenset(substitution_key(name) for name in rule["ingredients"]),
        candidates=tuple(dict.fromkeys(substitution_key(name) for name in rule.get("candidates", rule["ingredients"]))),
        roles=frozenset(rule["roles"]),
        step_pattern=re.compile(rule["step_pattern"]),
        block_pattern=re.compile(rule["block_pattern"]) if rule.get("block_pattern") else None,
        reason=rule["reason"],
        preserve_butter_flavor=rule.get("preserve_butter_flavor", False),
    )
    for rule in COOKING_RULE_DATA
]

BUTTER_INGREDIENTS = {"버터", "가염버터", "무염버터"}
BUTTER_NAME = r"(?<!땅콩)(?<!피넛)(?<!코코아)(?<!카카오)버터(?!헤드|넛|밀크)"
BUTTER_IN_TITLE = re.compile(BUTTER_NAME)
BUTTER_IN_FLAVOR_STEP = re.compile(
    rf"{BUTTER_NAME}(?:의)?(?:풍미|향|맛|소스|옷|크림)"
    rf"|(?:브라운|태운){BUTTER_NAME}"
    rf"|{BUTTER_NAME}.{{0,25}}(?:끼얹|바스팅|향을내|풍미를더|맛을내)"
    rf"|(?:마지막에|마지막으로|마무리로|불을끄고|불을끈뒤).{{0,20}}{BUTTER_NAME}.{{0,20}}(?:넣|더하|끼얹|바르|녹)"
)
NEUTRAL_OILS = {key for rule in FRIDGE_SUBSTITUTION_RULES if rule.preserve_butter_flavor for key in rule.candidates}


def item_keys(item):
    return {substitution_key(name) for name in (item["name"], item.get("normalized_name")) if name}


def requires_butter_flavor(recipe, target_items):
    butter = [item for item in target_items if item_keys(item) & BUTTER_INGREDIENTS]
    if not butter:
        return False
    if BUTTER_IN_TITLE.search(normalize(recipe["recipe_name"])):
        return True
    if any(item.get("role") in {"flavoring", "aromatic", "finishing"} for item in butter):
        return True
    return any(BUTTER_IN_FLAVOR_STEP.search(normalize(step.get("text") or "")) for step in recipe.get("steps") or ())


def lookup_substitution(recipe_id, ingredient):
    recipe = get_recipe_record(recipe_id)
    targets = substitution_targets(recipe, ingredient)
    names = {substitution_key(ingredient)} | set().union(*(item_keys(item) for item in targets))
    butter_flavor = requires_butter_flavor(recipe, targets)

    entries = []
    for entry in recipe.get("substitutions") or []:
        original = substitution_key(entry["original_ingredient"])
        if original in names or any(
            original.startswith(name) and original[len(name):len(name) + 1].isdigit()
            for name in names
        ):
            entry = {**entry, "substitutes": [option for option in entry["substitutes"]
                                             if not same_substitution_ingredient(option, names)]}
            if not entry["substitutes"]:
                continue
            if butter_flavor:
                options = [option for option in entry["substitutes"]
                           if not NEUTRAL_OILS & substitution_names({"ingredients": [{"name": option}]})]
                if options:
                    entries.append({**entry, "substitutes": options})
                continue
            entries.append(entry)
    return {
        "recipe_id": recipe_id,
        "recipe_name": recipe["recipe_name"],
        "ingredient": ingredient,
        "butter_flavor_required": butter_flavor,
        "substitutions": entries,
        "source": recipe.get("source") or {},
    }


def menu_names(recipe):
    names = {normalize(name) for name in [recipe["recipe_name"], *(recipe.get("aliases") or [])]}
    # 메뉴 그룹은 catalog_rules.json의 대표 요리명으로 변형 제목을 묶습니다.
    groups = {normalize(group) for group in MENU_GROUPS}
    return names | {group for group in groups if any(group in name for name in names)}


def rank_substitutes(options, stock):
    """보유 후보를 먼저 표시하고 원문의 후보 순서를 유지합니다."""
    return sorted(options, key=lambda option: substitution_key(option) not in stock)


def substitution_targets(recipe, ingredient):
    key = substitution_key(ingredient)
    matched = [item for item in recipe["ingredients"]
               if key in item_keys(item) or ingredient.strip() in item["name"].split()]
    if not matched and key in EXCLUSION_FAMILIES:
        family = [item for item in recipe["ingredients"]
                  if key in substitution_names({"ingredients": [item]})]
        if len({substitution_key(item.get("normalized_name") or item["name"]) for item in family}) == 1:
            return family
    return matched


def ingredient_step_evidence(recipe, keys):
    names = keys | {normalize(alias) for key in keys for alias in INGREDIENT_ALIASES.get(key, ())}
    terms = "|".join(r"\s*".join(map(re.escape, name)) for name in sorted(names, key=lambda name: (-len(name), name)))
    mention = re.compile(r"(?<!\w)(?:" + terms +
                         r")(?=$|\d|[^\w]|(?:으로|부터|까지|을|를|은|는|이|가|과|와|도|만|에|로)(?![가-힣]))")
    evidence = {}
    for step in recipe.get("steps") or ():
        text = step.get("text") or ""
        mentions = [sentence for sentence in re.split(r"(?<=[.!?])\s+|\n+", text) if mention.search(sentence)]
        if mentions:
            evidence[step["order"]] = (text, mentions)
    return evidence


def cooking_rule_evidence(recipe, target_items, *, infer_role=False):
    """대상 재료와 일치하고 원문의 금지 용도에 걸리지 않는 규칙을 고릅니다."""
    if not target_items:
        return [], {}
    roles = {item.get("role") for item in target_items}
    broad_roles = {None, "", "main", "vegetable", "seasoning", "side", "other", "additional"}
    target_keys = [item_keys(item) for item in target_items]
    butter_flavor = requires_butter_flavor(recipe, target_items)
    rules = [rule for rule in FRIDGE_SUBSTITUTION_RULES
             if all(rule.targets & keys for keys in target_keys)
             and not (rule.preserve_butter_flavor and butter_flavor)
             and roles <= (rule.roles | broad_roles if infer_role else rule.roles)]
    if not rules:
        return [], {}
    evidence = ingredient_step_evidence(recipe, set().union(*target_keys))
    sentences = [sentence for _, mentions in evidence.values() for sentence in mentions]
    rules = [rule for rule in rules
             if not (rule.block_pattern and any(rule.block_pattern.search(sentence) for sentence in sentences))]
    return rules, evidence


def matching_cooking_rules(recipe, target_items):
    rules, evidence = cooking_rule_evidence(recipe, target_items)
    return [rule for rule in rules
            if any(rule.step_pattern.search(sentence) for _, mentions in evidence.values() for sentence in mentions)]


def fridge_substitution_candidates(stock, target_keys, rules_for_target, allowed):
    options = {}
    for rule in rules_for_target:
        for key in rule.candidates:
            if key in stock and key not in target_keys and allowed(stock[key], inferred=True):
                options.setdefault(key, {"name": stock[key], "reason": rule.reason})
    return list(options.values())[:3]


def attach_substitution_evidence(options, rules, recipe, target_items):
    evidence = ingredient_step_evidence(recipe, set().union(*(item_keys(item) for item in target_items)))
    for option in options:
        key = substitution_key(option["name"])
        for rule in rules:
            if key not in rule.candidates:
                continue
            match = next(((order, sentence) for order, (_, mentions) in evidence.items()
                          for sentence in mentions if rule.step_pattern.search(sentence)), None)
            if match:
                option.update(purpose=rule.purpose, step_order=match[0], evidence=match[1],
                              relation="조리 용도에 따른 후보")
                break
    return options


def classify_rule_usage(recipe, ingredient, target_items, stock, target_keys, allowed, classify):
    rules, evidence = cooking_rule_evidence(recipe, target_items, infer_role=True)
    supported = [
        (rule, {order: text for order, (text, mentions) in evidence.items()
                if any(rule.step_pattern.search(sentence) for sentence in mentions)})
        for rule in rules if fridge_substitution_candidates(stock, target_keys, [rule], allowed)
    ]
    supported = [(rule, steps) for rule, steps in supported if steps]
    if not supported:
        return [], None
    # 대상 재료가 등장하는 모든 단계를 제공해, 모델이 한 단계만 보고 복수 용도를 놓치지 않게 합니다.
    steps = {order: text for order, (text, _) in evidence.items()}
    decision = classify(recipe["recipe_name"], ingredient, [rule.purpose for rule, _ in supported], steps)
    if decision is None:
        return [], None
    choice, order = decision
    rule, verified = supported[choice]
    if order not in verified:
        return [], None
    options = fridge_substitution_candidates(stock, target_keys, [rule], allowed)
    return options, {"purpose": rule.purpose, "step_order": order, "evidence": verified[order]}


def resolve_substitution(recipe_id, ingredient, exclude_ingredients=(), *, recipe_allowed=None,
                         substitute_allowed=None, inferred_allowed=None, fridge=None, classify_usage=None,
                         include_alternatives=True):
    selected = get_recipe_record(recipe_id)
    result = lookup_substitution(recipe_id, ingredient)
    target_items = substitution_targets(selected, ingredient)
    keys = {substitution_key(ingredient)} | set().union(*(item_keys(item) for item in target_items))
    excluded = {substitution_key(name) for name in exclude_ingredients}
    stock = {}
    for name, (amount, _) in (fridge or {}).items():
        if amount > 0:
            stock.setdefault(substitution_key(name), name)

    def allowed(name, *, inferred=False):
        return (not same_substitution_ingredient(name, keys)
                and not excluded & substitution_names({"ingredients": [{"name": name}]})
                and (substitute_allowed is None or substitute_allowed(name))
                and (not inferred or inferred_allowed is None or inferred_allowed(name)))

    def allowed_entries(entries):
        matches = []
        for entry in entries:
            choices = {}
            for name in entry["substitutes"]:
                key = substitution_key(name)
                if key not in keys and allowed(name):
                    choices.setdefault(key, name)
            options = rank_substitutes(choices.values(), stock)
            if options:
                available = [name for name in options
                             if (key := substitution_key(name)) in stock and allowed(stock[key])]
                matches.append({**entry, "substitutes": options, "available_substitutes": available})
        matches.sort(key=lambda entry: not entry["available_substitutes"])
        return matches

    result.update(substitutions=allowed_entries(result["substitutions"]), alternatives=[],
                  fridge_candidates=[], fridge_checked=fridge is not None)
    sources = result["substitutions"]
    if sources and (fridge is None or any(entry["available_substitutes"] for entry in sources)):
        return result
    if not target_items and not sources:
        result["kind"] = "unlisted"
        return result

    rules = matching_cooking_rules(selected, target_items)
    if stock:
        options = fridge_substitution_candidates(stock, keys, rules, allowed)
        if not options and classify_usage is not None:
            options, usage = classify_rule_usage(selected, ingredient, target_items, stock, keys, allowed, classify_usage)
            if usage:
                result["cooking_usage"] = usage
        if options:
            result["fridge_candidates"] = attach_substitution_evidence(
                options, cooking_rule_evidence(selected, target_items, infer_role=True)[0], selected, target_items)
    if sources:
        return result
    if not include_alternatives:
        return result

    cooking_uses = {rule.purpose for rule in rules}
    dish = menu_names(selected)
    similar = []
    free = []
    selected_names = exclusion_names(selected)
    catalog = _catalog.get()
    search_same_menu = not result["fridge_candidates"] and (fridge is None or bool(cooking_uses))
    if isinstance(catalog, ChatCatalog) and search_same_menu:
        load_recipe_records([row["recipe_id"] for row in catalog.titles()
                             if row["recipe_id"] != recipe_id and dish & menu_names(row)])
    try:
        recipes = catalog.values()
    except RecipeStoreError:
        if not result["fridge_candidates"]:
            raise
        log.warning("대체 후보 안내 중 대안 레시피를 조회하지 못했습니다.")
        return result
    for other in recipes:
        names = substitution_names(other)
        other_id = other["recipe_id"]
        if other_id == recipe_id or names & excluded:
            continue
        if recipe_allowed is not None and not recipe_allowed(other):
            continue
        same = bool(dish & menu_names(other))
        card = {k: other.get(k) for k in ("recipe_id", "recipe_name", "recipe_summary", "source")}
        if same and search_same_menu:
            record = get_recipe_record(other_id)
            for key in sorted(keys):
                if fridge is not None:
                    other_uses = {rule.purpose for rule in matching_cooking_rules(record, substitution_targets(record, key))}
                    if not cooking_uses & other_uses:
                        continue
                entries = allowed_entries(lookup_substitution(other_id, key)["substitutions"])
                if entries:
                    similar.append({**card, "substitutions": entries})
                    break
        if not keys & names:
            free.append((same, other["category"] == selected["category"],
                         len(base_names(other) & selected_names), card))
    if similar:
        similar.sort(key=lambda row: not any(entry["available_substitutes"] for entry in row["substitutions"]))
        result.update(kind="same_menu", alternatives=similar)
    else:
        free.sort(key=lambda row: row[:3], reverse=True)
        result.update(kind="without", alternatives=[row[3] for row in free[:3]])
    return result


_NO_SUBSTITUTE_STEP_USES = (
    (re.compile(r"휘핑|거품을\s*내"), "거품을 내는 재료로 써요. 대신 쓰려면 같은 방식으로 휘핑할 수 있어야 해요."),
    (re.compile(r"찰기|쫀득"), "반죽에 찰기를 줘 모양을 잡는 데 써요. 반죽을 뭉치는 것만으로는 원문의 쫀득한 식감을 유지하기 어려워요."),
    (re.compile(r"구멍.{0,30}(?:소를|속을)"), "구멍에 소를 채우는 데 써요. 같은 방식으로 만들려면 소를 채울 수 있는 구조가 필요해요."),
    (re.compile(r"김\s*위에\s*밥"), "밥과 속재료를 얇게 감싸는 데 써요. 같은 결과를 내려면 김의 맛과 말았을 때의 형태를 함께 유지해야 해요."),
)


def no_substitute_explanation(recipe, ingredient, *, butter_flavor):
    """선택한 원문에서 확인한 용도와 별도로 생략할 수 있는 마무리를 설명합니다."""
    targets = substitution_targets(recipe, ingredient)
    keys = set().union(*(item_keys(item) for item in targets))
    if not keys:
        return "", ""
    if normalize("김밥 김") in keys:
        keys.add("김")  # 재료 목록의 '김밥 김'을 조리 단계에서 '김'으로 줄여 쓰기도 합니다.
    evidence = ingredient_step_evidence(recipe, keys)
    leavening = any(item.get("role") == "leavening" for item in targets)
    for order, (text, mentions) in evidence.items():
        prefix = f"**원문 {order}단계**에서 {ingredient}의 쓰임을 보면, "
        if leavening:
            return f"**원문 {order}단계**에서 {ingredient}는 반죽을 부풀리는 역할을 해요.", ""
        if butter_flavor and re.search(r"버터\s*향|풍미", text):
            reason = (prefix + "버터를 넣어 풍미를 입히는 단계예요. "
                      "팬에 두르는 기름만으로는 같은 풍미를 내기 어려워요.")
            next_step = ""
            if (len(evidence) == 1 and re.search(r"거의\s*다\s*익", text)
                    and re.search(r"버터를\s*(?:마지막에|마무리로)\s*넣", text)
                    and re.search(r"불을\s*약하게\s*줄", text) and re.search(r"빠르게\s*섞", text)):
                next_step = ("**버터 없이 마무리하려면** 재료를 충분히 익힌 뒤, 버터를 넣는 부분을 건너뛰고 "
                             "약불에서 빠르게 섞어 주세요. 버터 향은 빠져요.")
            return reason, next_step
        for pattern, explanation in _NO_SUBSTITUTE_STEP_USES:
            if any(pattern.search(sentence) for sentence in mentions):
                return prefix + explanation, ""
    for order, (_, mentions) in evidence.items():
        passage = next((" ".join(sentence.split()) for sentence in mentions
                        if not re.search(r"대신|대체|또는|생략", sentence)), "")
        if not passage:
            continue
        if len(passage) > 110:
            passage = passage[:107].rstrip() + "…"
        use = f"**원문 {order}단계**에서는 이렇게 사용해요. “{passage}”"
        if butter_flavor:
            use += " 이 요리에서 버터는 풍미를 내는 재료예요."
        return use, ""
    return "", ""


def substitution_answer(data):
    ingredient = data["ingredient"]
    sources = data["substitutions"]
    available = list(dict.fromkeys(name for entry in sources for name in entry["available_substitutes"]))
    if available:
        return f'{data["recipe_name"]} 원문에 나온 {ingredient} 대체재 중 냉장고에 {", ".join(available)}이(가) 있어요.'
    if data["fridge_candidates"]:
        options = ", ".join(row["name"] for row in data["fridge_candidates"])
        source_status = ("원문 대체재는 현재 냉장고에 없어요." if sources else
                         f"원문에서 {ingredient} 대체 안내를 찾지 못했어요.")
        answer = (f"{source_status} 냉장고에 있는 {options}은(는) 조리 용도에 맞는 대체 후보예요. "
                  "분량은 확인이 필요해요.")
        if data["alternatives"]:
            answer += f"\n\n{ingredient} 없이 만드는 다른 레시피도 아래에서 볼 수 있어요."
        return answer
    explanation, next_step = "", ""
    if data.get("kind") != "unlisted" and (data["fridge_checked"] or not sources):
        explanation, next_step = no_substitute_explanation(
            get_recipe_record(data["recipe_id"]), ingredient, butter_flavor=data["butter_flavor_required"],
        )
    if sources:
        options = list(dict.fromkeys(name for entry in sources for name in entry["substitutes"]))
        answer = f'{data["recipe_name"]} 원문에서 안내하는 {ingredient} 대체재는 {", ".join(options)}입니다.'
        if data["fridge_checked"]:
            answer += " 현재 냉장고에서 조리 용도에 맞는 대체재를 확인하지 못했어요."
        return "\n\n".join(filter(None, (answer, explanation)))
    if data["kind"] == "unlisted":
        return f'선택한 {data["recipe_name"]} 레시피의 재료 목록에서 {ingredient}을(를) 확인하지 못했어요.'
    if data["kind"] == "same_menu":
        answer = f"선택한 원문에는 {ingredient} 대체 안내가 없습니다. 같은 메뉴의 다른 원문에서 대체재를 찾았습니다."
        return "\n\n".join(filter(None, (answer, explanation)))
    if explanation:
        if data["fridge_checked"]:
            answer = "냉장고에서 **같은 역할을 할 대체재를 확인하지 못했어요.**"
        else:
            answer = "선택한 원문에서 **같은 역할을 할 대체재를 확인하지 못했어요.**"
        if not next_step and data["alternatives"]:
            next_step = f"{ingredient} 없이 만드는 다른 레시피를 아래에서 볼 수 있어요."
        return "\n\n".join(filter(None, (answer, explanation, next_step)))
    if data["butter_flavor_required"]:
        answer = "이 요리에서 버터는 풍미를 내는 재료예요. 같은 역할을 할 대체재를 찾지 못했어요."
        return answer + (" 버터 없이 만드는 다른 레시피를 보여드릴게요." if data["alternatives"] else "")
    if data["alternatives"]:
        return f"{ingredient} 대체재를 찾지 못했어요. 대신 재료 목록에 {ingredient}이(가) 없는 레시피를 보여드릴게요."
    return f"{ingredient} 대체재를 확인하지 못했어요."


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
