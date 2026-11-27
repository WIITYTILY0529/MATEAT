"""Shared validation of the active user and inventory view."""
from copy import deepcopy
from .boundaries import UserProfile
from .models import DomainError, IngredientDetail, RecipeDetail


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
