"""Shared final checks and canonical candidate construction, independent of SQL."""
from copy import deepcopy
from .boundaries import SearchCandidate, UserProfile
from .models import DomainError, IngredientDetail, RecipeDetail, Session

LEVELS = {"beginner":0,"intermediate":1,"advanced":2}


def profile_data(repository, user_id: str) -> dict:
    try:profile = UserProfile.model_validate(repository.get_user_profile(user_id)).model_dump()
    except ValueError:raise DomainError("사용자 조회 데이터의 형식을 확인해 주세요.") from None
    if profile["id"] != user_id:
        raise DomainError("사용자 조회 결과의 소유자가 일치하지 않습니다.")
    return profile


def recipe_view(recipe: dict, *, use_fridge: bool) -> dict:
    RecipeDetail.model_validate(recipe)
    result = deepcopy(recipe)
    result["use_fridge"] = use_fridge
    for item in result["ingredients"]:
        IngredientDetail.model_validate(item)
        status = item.get("inventory_status") if use_fridge else "not_checked"
        if status not in {"in_fridge","missing","not_checked"}:
            raise ValueError("Invalid inventory status")
        item["inventory_status"] = status
        # Derive actions rather than trusting arbitrary adapter-provided actions.
        item["actions"] = (["shop"]+(["skip"] if item.get("can_skip") and item.get("skip_effects") else [])) if use_fridge and status=="missing" else []
    result["inventory_summary"] = {"matched_count":sum(i["inventory_status"]=="in_fridge" for i in result["ingredients"]) if use_fridge else None,
                                   "total_count":len(result["ingredients"]),"quantity_checked":False}
    return result


def guard_recipe(session: Session, recipe: dict, profile: dict, *, allow_development: bool):
    RecipeDetail.model_validate(recipe)
    if recipe["difficulty"] not in LEVELS:
        raise DomainError("레시피 난이도 값이 올바르지 않습니다.")
    if recipe["source"].get("kind")=="synthetic_demo" and not allow_development:
        raise DomainError("검토 자료 모드에서는 개발용 레시피를 사용할 수 없습니다.")
    excluded=set(profile["excluded_allergens"])|set(session.excluded_allergens)
    # Dietary compatibility must be supplied explicitly by the recipe adapter.
    # Missing metadata is never inferred from a dish name or an absence of meat tags.
    diets = set(profile.get('dietary_restrictions', []))
    if diets and not diets <= set(recipe.get('dietary_tags', [])):
        raise DomainError('설정한 식단 제한에 적합하다는 확인 자료가 없는 레시피입니다.')
    preferred_time = profile.get('preferred_max_minutes')
    if preferred_time is not None and recipe['estimated_minutes'] > preferred_time:
        raise DomainError('프로필의 선호 조리 시간을 초과하는 레시피입니다.')
    if any(excluded.intersection(i["allergens"]) for i in recipe["ingredients"]):
        raise DomainError("설정한 알레르기 제외 조건과 맞지 않는 재료가 있는 레시피입니다.")
    maximum=session.max_difficulty or profile["skill_level"]
    if maximum not in LEVELS or LEVELS[recipe["difficulty"]]>LEVELS[maximum]:
        raise DomainError("현재 숙련도 조건보다 어려운 레시피입니다.")
    if not set(recipe["tool_ids"])<=set(profile["available_tools"]):
        raise DomainError("현재 프로필의 조리도구로 만들 수 없는 레시피입니다.")
    if session.max_minutes is not None and recipe["estimated_minutes"]>session.max_minutes:
        raise DomainError("현재 제한 시간을 초과하는 레시피입니다.")


def candidate(recipe: dict, session: Session, profile: dict, *, include_missing: bool, query: str | None) -> dict:
    if query and query.strip().casefold() not in (recipe["title"]+" "+(recipe.get("title_en") or "")).casefold():
        raise DomainError("검색어와 일치하지 않는 후보입니다.")
    missing=[i["ingredient_id"] for i in recipe["ingredients"] if i["required"] and i["inventory_status"]=="missing"] if session.use_fridge else None
    unknown=[i["ingredient_id"] for i in recipe["ingredients"] if i["required"] and i["inventory_status"]=="not_checked"] if session.use_fridge else None
    if session.use_fridge and (missing or unknown) and not include_missing:
        raise DomainError("필수 재료가 부족하거나 보유 여부가 미확인인 후보입니다.")
    matches=sorted(set(recipe.get("tags",[])) & (set(profile["preferences"])|set(profile["favorite_foods"])))
    reasons=[("필수 재료 종류 보유" if not missing and not unknown else "부족하거나 미확인인 필수 재료 있음") if session.use_fridge else "냉장고 재료를 사용하지 않은 검색",
             "선택한 숙련도와 조리도구 조건 충족"]
    if matches:reasons.append("명시적 선호 태그 일치: "+", ".join(matches))
    return SearchCandidate(recipe_id=recipe["id"],title=recipe["title"],estimated_minutes=recipe["estimated_minutes"],difficulty=recipe["difficulty"],
        missing_ingredient_ids=missing,unknown_ingredient_ids=unknown,preference_matches=matches,reasons=reasons,use_fridge=session.use_fridge,data_type=recipe["data_type"]).model_dump()
