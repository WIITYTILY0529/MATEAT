"""냉장고 재고와 레시피 필요량 비교."""
import math
from datetime import date
from decimal import Decimal
import re

from .errors import InputError
from .preferences import cuisine_score
from .catalog import _OMITTED, exclusion_key, get_recipe, search_recipes

# 새 체험·비로그인 세션의 재고. 로그인한 사용자는 계정에 저장된 재고를 읽습니다.
DEFAULT_FRIDGE = {
    "계란": (6, "개"),
    "돼지고기": (200, "g"),
    "닭고기": (300, "g"),
    "두부": (300, "g"),
    "참치캔": (150, "g"),
    "어묵": (200, "g"),
    "양파": (1, "개"),
    "대파": (1, "개"),
    "감자": (2, "개"),
    "당근": (1, "개"),
    "애호박": (1, "개"),
    "양배추": (300, "g"),
    "마늘": (50, "g"),
    "콩나물": (300, "g"),
    "버섯": (200, "g"),
    "오이": (1, "개"),
    "우유": (500, "ml"),
    "버터": (100, "g"),
    "김치": (600, "g"),
    "밥": (420, "g"),
    # 기본 상비 재료
    "소금": (100, "g"),
    "설탕": (200, "g"),
    "진간장": (250, "ml"),
    "식용유": (500, "ml"),
    "참기름": (150, "ml"),
    "고춧가루": (100, "g"),
    "고추장": (200, "g"),
    "된장": (200, "g"),
    "후추": (30, "g"),
    "식초": (250, "ml"),
}

# 냉장고 재고에 쓸 수 있는 단위. 레시피와 비교할 때는 kg→g, L→ml로 바꿔 같은 단위끼리 비교합니다.
UNITS = ("kg", "g", "ml", "L", "개", "팩")
BASE_UNITS = {"kg": ("g", 1000), "L": ("ml", 1000), "l": ("ml", 1000)}
VOLUME_UNITS = {
    "ml": 1, "㎖": 1, "큰술": 15, "tbsp": 15, "tablespoon": 15, "tablespoons": 15,
    "작은술": 5, "tsp": 5, "teaspoon": 5, "teaspoons": 5,
}
HEAPED_MEASURE = re.compile(r"볼록|수북|듬뿍|\bheaped\b", re.IGNORECASE)


def base_amount(amount, unit):
    to, factor = BASE_UNITS.get(unit, (unit, 1))
    return amount * factor, to


def comparison_amount(amount, unit, name):
    unit = "".join(unit.split())
    if unit in ("T", "t"):
        return amount * (15 if unit == "T" else 5), "ml"
    volume_factor = VOLUME_UNITS.get(unit.casefold())
    if volume_factor:
        return amount * volume_factor, "ml"
    if name == "대파" and unit == "대":
        return amount, "개"
    return base_amount(amount, unit)


def recipe_comparison_measure(item, name):
    """비교에 쓸 범위와 기본 단위를 준비합니다. 확인할 수 없는 양은 None입니다."""
    unit = item.get("unit")
    low = item.get("amount_min")
    high = item.get("amount_max")
    if low is None:
        low = item.get("amount_value")
    if high is None:
        high = item.get("amount_value")
    if (not isinstance(unit, str) or not unit.strip()
            or any(type(value) not in (int, float) or not 0 < value < 1e9 for value in (low, high))
            or low > high):
        return None
    if HEAPED_MEASURE.search(item.get("amount_raw") or ""):
        return None
    low, _ = comparison_amount(low, unit, name)
    high, unit = comparison_amount(high, unit, name)
    return {"min": low, "max": high, "unit": unit}


def compare_fridge(recipe, fridge):
    stocks = {}
    for name, stock in fridge.items():
        if stock[0] > 0:
            stocks.setdefault(exclusion_key(name), []).append(stock)
    # 같은 재료가 여러 구성에 쓰이면 필요량을 합산합니다.
    required = {}
    for item in recipe["ingredients"]:
        if not item.get("optional"):
            name = item.get("normalized_name") or item["name"]
            required.setdefault(exclusion_key(name), (name, []))[1].append(item)
    covered = 0
    present = 0
    details = []
    missing = []  # 없거나 모자라서 사야 하는 재료 이름(화면에서 구매 링크를 붙입니다). 물은 뺍니다.
    for key, (name, items) in required.items():
        stock = stocks.get(key)
        if not stock:
            details.append(f"{name} 없음")
            if key != "물":
                missing.append(name)
            continue
        present += 1
        available = {}
        for amount, unit in stock:
            amount, unit = comparison_amount(amount, unit, key)
            available[unit] = available.get(unit, 0) + amount
        needed = {}
        unknown = []
        for item in items:
            measure = recipe_comparison_measure(item, key)
            if measure is None or measure["unit"] not in available:
                unknown.append(item.get("amount_raw") or "필요량 확인")
                continue
            unit = measure["unit"]
            needed[unit] = needed.get(unit, 0) + measure["max"]
        shortages = [(unit, amount - available[unit]) for unit, amount in needed.items()
                     if amount - available[unit] > 1e-9]
        if not unknown and not shortages:
            covered += 1
        if unknown:
            saved = ", ".join(f"{amount:g}{unit}" for amount, unit in stock)
            details.append(f"{name} 보유 {saved} · 필요 {', '.join(unknown)}")
        if shortages:
            details.extend(f"{name} {amount:g}{unit} 부족" for unit, amount in shortages)
            if key != "물":
                missing.append(name)
    total = len(required)
    return covered, present, total, details, missing


def list_fridge_items(*, fridge=None):
    fridge = DEFAULT_FRIDGE if fridge is None else fridge
    return [
        {"name": name, "amount": amount, "unit": unit}
        for name, (amount, unit) in fridge.items() if amount > 0
    ]


def compare_recipe_to_fridge(recipe_id, *, fridge=None):
    recipe = get_recipe(recipe_id)
    fridge = DEFAULT_FRIDGE if fridge is None else fridge
    covered, present, total, details, missing = compare_fridge(recipe, fridge)
    return {
        "recipe_id": recipe_id,
        "recipe_name": recipe["recipe_name"],
        "cuisine": recipe.get("cuisine"),
        "covered": covered,
        "present": present,
        "total": total,
        "details": details,
        "missing": missing,
        "source": recipe.get("source") or {},
    }


def ranked_fridge_matches(matches, *, fridge=None, preferences=None, favorites=()):
    ranked = [compare_recipe_to_fridge(item["recipe_id"], fridge=fridge) for item in matches]
    ranked = [row for row in ranked if row["present"]]
    ranked.sort(key=lambda row: (row["covered"] / row["total"],
                                 row["present"] / row["total"],
                                 cuisine_score(row["cuisine"], preferences),
                                 row["recipe_id"] in favorites), reverse=True)
    return ranked


def find_recipes_by_fridge(include_ingredients=_OMITTED, exclude_ingredients=_OMITTED, dish_name=None,
                           max_minutes=None, cooking_tools=_OMITTED, *, fridge=None, preferences=None, favorites=(),
                           on_compare=None):
    matches = search_recipes(include_ingredients, exclude_ingredients, dish_name, max_minutes, cooking_tools)
    if matches and on_compare:
        on_compare()
    by_id = {item["recipe_id"]: item for item in matches}
    return [
        {**by_id[row["recipe_id"]], "fridge": row}
        for row in ranked_fridge_matches(matches, fridge=fridge, preferences=preferences, favorites=favorites)
    ]


def completion_ingredients(recipe, fridge):
    """레시피의 재료와 수정할 수 있는 실제 재고 항목을 돌려줍니다."""
    stock_by_key = {}
    for item in list_fridge_items(fridge=fridge):
        stock_by_key.setdefault(exclusion_key(item["name"]), []).append(item)
    rows = {}
    for ingredient in recipe["ingredients"]:
        key = exclusion_key(ingredient.get("normalized_name") or ingredient["name"])
        row = rows.setdefault(key, {
            "name": ingredient["name"], "amounts": [], "stock": stock_by_key.get(key, []),
        })
        if ingredient.get("amount_raw"):
            row["amounts"].append(ingredient["amount_raw"])
    return list(rows.values())

def suggest_used(recipe, name, stock):
    """레시피 분량을 재고의 기본 단위(g, ml, 개)로 환산한 사용량. 환산할 수 없으면 None입니다."""
    key, (have, unit) = exclusion_key(name), base_amount(*stock)
    items = [item for item in recipe["ingredients"]
             if exclusion_key(item.get("normalized_name") or item["name"]) == key]
    if not items or any(item.get("amount_value") is None or base_amount(1, item.get("unit"))[1] != unit for item in items):
        return None
    return min(have, round(sum(base_amount(item["amount_value"], item["unit"])[0] for item in items), 6))


def use_stock(fridge, used):
    """요리에 쓴 만큼 뺀 새 재고. 0이 된 재료는 지웁니다. used는 {이름: {amount, unit}}입니다."""
    updated = fridge.copy()
    for name, value in used.items():
        stock, unit = fridge[name]
        amount, used_unit = (value.get("amount"), value.get("unit")) if isinstance(value, dict) else (None, None)
        if type(amount) not in (int, float) or not 0 < amount < 1e9 or not isinstance(used_unit, str):
            raise InputError(f"{name}의 사용량은 0보다 큰 숫자로 입력해 주세요.")
        have, base = base_amount(stock, unit)
        spent, spent_base = base_amount(amount, used_unit)
        if base != spent_base:
            raise InputError(f"{name}의 단위를 확인해 주세요.")
        left = round(have - spent, 6)
        if left < 0:
            raise InputError(f"{name}은(는) {stock:g}{unit}만 있어요. 사용량을 확인해 주세요.")
        if left:
            updated[name] = (round(left / (have / stock), 9), unit)
        else:
            del updated[name]
    return updated


def stock_name(fridge, name):
    key = exclusion_key(name)
    return next((item for item in fridge if exclusion_key(item) == key), name)


def stock_details(data):
    details = {}
    if "storage_location" in data:
        location = data["storage_location"]
        if location not in (None, "fridge", "freezer", "pantry"):
            raise InputError("보관 위치를 다시 선택해 주세요.")
        details["storage_location"] = location
    if "use_by" in data:
        value = data["use_by"]
        if value is not None:
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except (ValueError, TypeError):
                raise InputError("소비기한을 날짜로 입력해 주세요.") from None
        details["use_by"] = value
    return details


def edit_stock(fridge, data):
    """검증한 재고 변경을 새 사본에 적용합니다."""
    if not isinstance(data, dict):
        raise InputError("재고 변경 요청 형식을 확인해 주세요.")
    action, name = data.get("action"), data.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        raise InputError("재료 이름을 입력해 주세요. 최대 100자입니다.")
    name = name.strip()
    if action == "delete":
        return {key: stock for key, stock in fridge.items() if key != name}
    if action not in ("save", "purchase"):
        raise InputError("지원하지 않는 재고 변경입니다.")

    amount, unit = data.get("amount"), data.get("unit")
    try:
        valid_amount = type(amount) in (int, float) and amount > 0 and math.isfinite(amount)
    except OverflowError:
        valid_amount = False
    if not valid_amount:
        raise InputError("수량은 0보다 큰 숫자로 입력해 주세요.")
    if unit not in UNITS:
        raise InputError("단위는 kg, g, ml, L, 개, 팩 중에서 골라 주세요.")
    matching_name = stock_name(fridge, name)
    if action == "purchase" and matching_name in fridge:
        current, current_unit = fridge[matching_name]
        current_base, current_kind = base_amount(current, current_unit)
        added_base, added_kind = base_amount(amount, unit)
        if current_kind != added_kind:
            raise InputError(f"냉장고의 {matching_name}은(는) {current_unit} 단위로 보관 중이에요. 같은 단위로 입력해 주세요.")
        factor, _ = base_amount(1, current_unit)
        amount = round((current_base + added_base) / factor, 9)
        if not math.isfinite(amount):
            raise InputError("합산한 수량이 너무 커요.")
        unit = current_unit
    updated = fridge.copy()
    updated[matching_name] = (amount, unit)
    return updated


def preview_stock_changes(fridge, changes):
    """채팅에서 요청한 변경을 사본에 계산하고, 실제 재고 차이를 보여 줍니다."""
    updated = fridge
    for change in changes:
        action, name = change["action"], change["name"].strip()
        matches = [item for item in updated if exclusion_key(item) == exclusion_key(name)]
        if name not in updated and len(matches) > 1:
            raise InputError(f"'{name}'과 비슷한 이름이 여러 개 있어요. 냉장고에 표시된 이름을 알려 주세요.")
        name = name if name in updated or not matches else matches[0]
        old = updated.get(name)
        if action in ("delete", "update") and old is None:
            raise InputError(f"냉장고에서 '{name}'을(를) 찾지 못했어요. 재료 이름을 다시 확인해 주세요.")
        if action == "delete":
            if change["amount"] is not None or change["unit"] is not None:
                raise InputError(f"'{name}'을(를) 일부만 뺄 거라면 변경 후 수량을 알려 주세요.")
            updated = edit_stock(updated, {"action": "delete", "name": name})
            continue

        amount, unit = change["amount"], change["unit"]
        if action == "update" and unit is None:
            unit = old[1]
        updated_stock = edit_stock({}, {"action": "save", "name": name, "amount": amount, "unit": unit})
        if action == "add" and old:
            before, before_unit = base_amount(Decimal(str(old[0])), old[1])
            extra, extra_unit = base_amount(Decimal(str(amount)), unit)
            if before_unit != extra_unit:
                raise InputError(f"'{name}'의 현재 단위는 {old[1]}예요. 서로 바꿀 수 있는 단위로 알려 주세요.")
            unit = old[1]
            amount = float((before + extra) / base_amount(1, unit)[0])
            updated_stock = edit_stock({}, {"action": "save", "name": name, "amount": amount, "unit": unit})
        updated = {**updated, **updated_stock}

    def display(stock):
        return f"{str(stock[0]).removesuffix('.0')}{stock[1]}" if stock else "없음"

    lines = []
    for name in dict.fromkeys([*fridge, *updated]):
        before, after = fridge.get(name), updated.get(name)
        if before != after:
            action = "추가" if before is None else "삭제" if after is None else "수정"
            lines.append(f"- {action} · {name} · {display(before)} → {display(after)}")
    return updated, lines
