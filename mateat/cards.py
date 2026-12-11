"""화면에 그리는 레시피 자료: 조리 카드와 홈 추천 목록."""
import logging
import re
from zlib import crc32

from .catalog import (_catalog, exclusion_key, get_recipe_record, lookup_substitution, normalize, rank_substitutes,
                      recipe_details, recipe_time, substitution_key)
from .fridge import comparison_amount, compare_fridge, compare_recipe_to_fridge, recipe_comparison_measure
from .difficulty import normalize_difficulty
from .diet import preferred_minutes
from .preferences import NEUTRAL_SCORE, cuisine_score
from .recipe_store import RecipeStoreError, recipe_blogger_citations, recipe_time_displays, recipes_by_id

HOME_LIMIT = 30
log = logging.getLogger("mateat")


def difficulty(recipe):
    info = normalize_difficulty(recipe)
    return info['label'] if info['code'] != 'unknown' else None


def summary(recipe, diet):
    """목록 카드에 쓰는 값."""
    return {
        "recipe_id": recipe["recipe_id"], "recipe_name": recipe["recipe_name"],
        "recipe_summary": recipe.get("recipe_summary"), "category": recipe.get("category"),
        "cuisine": recipe.get("cuisine"), "time": recipe_time(recipe), "servings": recipe.get("servings"),
        "difficulty": difficulty(recipe), "difficulty_info": normalize_difficulty(recipe), "likes": (recipe.get("engagement") or {}).get("likes"),
        "art": list(dict.fromkeys(item.get("normalized_name") or item["name"] for item in recipe["ingredients"])),
        "source": recipe.get("source") or {}, "diet": diet.check(recipe),
    }


def recipe_card(recipe_id, session, *, use_fridge=False, fridge=None, include_time_display=True):
    """조리 카드. 냉장고를 쓰면 재료마다 보유 여부와, 원문에 있는 대체재를 붙입니다."""
    recipe, diet = get_recipe_record(recipe_id), session.diet
    if use_fridge and fridge is None:
        fridge = compare_recipe_to_fridge(recipe_id, fridge=session.fridge)
    stock = {exclusion_key(name) for name, (amount, _) in session.fridge.items() if amount > 0}
    substitute_stock = ({substitution_key(name) for name, (amount, _) in session.fridge.items() if amount > 0}
                        if use_fridge else set())
    missing = {exclusion_key(name) for name in fridge["missing"]} if fridge else set()
    stock_rows = {}
    if use_fridge:
        for label, (amount, unit) in session.fridge.items():
            if amount <= 0:
                continue
            key = exclusion_key(label)
            comparable_amount, comparable_unit = comparison_amount(amount, unit, key)
            stock_rows.setdefault(key, []).append({
                "amount": amount, "unit": unit, "comparison_amount": comparable_amount, "comparison_unit": comparable_unit,
            })
    names = [item["name"] for item in recipe["ingredients"]]
    details = recipe_details(recipe_id)
    for row, item in zip(details["ingredients"], recipe["ingredients"]):
        name = item.get("normalized_name") or item["name"]
        key = exclusion_key(name)
        if names.count(item["name"]) > 1:  # 같은 이름이 여러 번 나오면 상품명이나 쓰임새로 구분합니다.
            row["note"] = item.get("product_name") or item.get("component")
        row["shop"] = name
        row["stock_key"] = key
        row["measure"] = {field: item.get(field) for field in ("amount_value", "amount_min", "amount_max", "unit")}
        row["comparison_measure"] = recipe_comparison_measure(item, key)
        row["stock"] = stock_rows.get(key, [])
        row["state"] = None if not fridge or key == "물" else \
            "missing" if key in missing else "have" if key in stock else None
        found = lookup_substitution(recipe_id, name)["substitutions"]
        options = dict.fromkeys(s for entry in found for s in entry["substitutes"]
                                if not diet.ingredient(s)[0] and diet.allows_ingredient_recommendation(s))
        row["substitutes"] = rank_substitutes(options, substitute_stock)
        row["available_substitutes"] = [s for s in row["substitutes"] if substitution_key(s) in substitute_stock]
    card = {**details, **summary(recipe, diet), "tips": recipe.get("tips") or [],
            "ingredients": details["ingredients"], "fridge": fridge,
            "timed_steps": (recipe.get("time") or {}).get("timed_steps") or []}
    if use_fridge:
        names_in_steps = [re.compile(r"(?<![가-힣A-Za-z])" + re.escape(row["name"]) +
                                     r"(?=(?:을|를|이|가|과|와|은|는|에|도)?(?:[^가-힣A-Za-z]|$))")
                          for row in card["ingredients"]]
        for step in card["steps"]:
            step["ingredient_indexes"] = [index for index, pattern in enumerate(names_in_steps)
                                          if pattern.search(step["text"])]
    if include_time_display:
        add_time_displays([card])
    return card


def add_time_displays(cards):
    """표시용 예상 시간만 추가합니다. 원문 시간·필터·조리 단계는 바꾸지 않습니다."""
    ids = [r['recipe_id'] for r in cards if not r['time']['time_known']]
    if not ids:
        return cards
    try:
        estimates = recipe_time_displays(ids)
    except RecipeStoreError:
        log.warning('화면용 예상 시간 조회 실패')
        return cards
    for card in cards:
        e = estimates.get(card['recipe_id'])
        if card['recipe_id'] not in ids or not e or e.get('status') != 'estimated':
            continue
        lo, hi = e.get('cooking_minutes_min'), e.get('cooking_minutes_max')
        if type(lo) is int and type(hi) is int and 0 < lo <= hi <= 43200:
            card['time_estimate'] = e
    return cards


def add_search_metrics(cards, candidate_ids):
    """검색 카드에 레시피별 예시 평가와 작성자의 실제 AI 인용수를 표시합니다."""
    ids = {card["recipe_id"] for card in cards} & set(candidate_ids)
    if not ids:
        return
    try:
        citations = recipe_blogger_citations(ids)
    except RecipeStoreError as error:
        log.warning("검색 카드 AI 인용수 조회 실패 (%s)", type(error).__name__)
        citations = {}
    for card in cards:
        recipe_id = card["recipe_id"]
        if recipe_id in ids:
            # 다시 검색하거나 페이지를 펼쳐도 같은 레시피의 예시 평가가 유지됩니다.
            seed = crc32(recipe_id.encode("utf-8"))
            card["search_metrics"] = {
                "sample_rating": (40 + seed % 10) / 10,
                "sample_review_count": 4 + seed % 43,
                "blogger_ai_citations": citations.get(recipe_id),
            }


def home_rows(session, *, fridge_weight=2, fridge_coverage_offset=0):
    """홈 추천: 알레르기·식단에 맞지 않는 것을 빼고, 내 설정 점수 → 공감 수 순입니다."""
    profile, diet = session.user_profile, session.diet
    limit = preferred_minutes(profile.get("time"))
    liked = [normalize(item) for item in session.profile.get("preferred_foods") or []]
    disliked = {exclusion_key(item) for item in session.profile.get("disliked_ingredients") or []}
    available = {exclusion_key(item) for item in profile.get("available_ingredients", [])}
    rows = []
    for recipe in _catalog.get().values():
        if not diet.allows_recommendation(recipe):
            continue
        row = summary(recipe, diet)
        if row["diet"]["status"] == "blocked":
            continue
        minutes, known = row["time"]["minutes"], row["time"]["time_known"]
        taste = cuisine_score(row["cuisine"], session.preferences)
        text = normalize(" ".join([recipe["recipe_name"], *(recipe.get("aliases") or []),
                                   recipe.get("category") or "", recipe.get("cuisine") or ""]))
        likes_food = any(item in text for item in liked)
        match = compare_recipe_to_fridge(recipe["recipe_id"], fridge=session.fridge) if session.signed_in else None
        row["fridge"] = match
        share = match["present"] / match["total"] if match and match["total"] else 0
        ranking_share = match["present"] / (match["total"] + fridge_coverage_offset) if match and match["total"] else 0
        fits_time = bool(limit and known and minutes <= limit)
        favorite = recipe["recipe_id"] in session.favorites
        meal_ingredients = {exclusion_key(name) for name in row["art"]}
        hated = bool(disliked & meal_ingredients)
        uses_available = bool(available & meal_ingredients)
        score = 2 * likes_food + (taste - NEUTRAL_SCORE) + favorite + fridge_weight * ranking_share + fits_time - 2 * hated + 0.5 * uses_available
        if limit and known and minutes > limit:
            score -= 1
        row["badge"] = (["내 냉장고 재료 %d/%d" % (match["present"], match["total"]), "olive"] if share >= 0.5 else
                        ["좋아하는 음식이에요", "pink"] if likes_food else
                        ["찜한 요리", "pink"] if favorite else
                        [f"선호하는 {row['cuisine']}", "sage"] if taste > NEUTRAL_SCORE else
                        [f"{profile['time']}로 만들어요", "olive"] if fits_time else
                        [f"네이버 공감 {row['likes']}", "peach"] if row["likes"] else
                        [row["category"] or "네이버 블로그 레시피", "sand"])
        rows.append((score, row["likes"] or 0, row))
    rows.sort(key=lambda item: (-item[0], -item[1]))
    return [row for _, _, row in rows]

def add_fridge_amount_details(rows, session):
    """표시할 카드만 원문 재료를 조회해 상세와 같은 분량으로 비교합니다."""
    if not session or not session.signed_in:
        return
    matches = {row["recipe_id"]: row["fridge"] for row in rows if row.get("fridge")}
    if not matches:
        return
    for recipe in recipes_by_id(matches, "recipe_id,ingredients:original_record->ingredients"):
        covered, present, total, details, missing = compare_fridge(recipe, session.fridge)
        matches[recipe["recipe_id"]].update(covered=covered, present=present, total=total, details=details, missing=missing)


def home(session):
    rows = home_rows(session)[:HOME_LIMIT]
    add_fridge_amount_details(rows, session)
    return add_time_displays(rows)
