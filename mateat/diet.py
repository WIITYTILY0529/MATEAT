"""프로필 검증과 알레르기·식단 판단(mateat_mock.ingredient_tags)."""
from .catalog import exclusion_key, normalize
from .errors import InputError
from .recipe_store import RecipeStoreError, query_all

ALLERGIES = {"견과류": "nuts", "유제품": "dairy", "계란": "egg", "해산물": "seafood", "글루텐": "gluten"}
# 저탄수는 재료만으로 판단할 수 없어 거르지 않고 챗봇이 참고만 합니다.
DIETS = {"채식": {"meat", "seafood"}, "비건": {"meat", "seafood", "dairy", "egg", "honey"}, "페스코": {"meat"}, "저탄수": set()}
LABELS = {"meat": "육류", "seafood": "해산물", "dairy": "유제품", "egg": "계란", "gluten": "글루텐",
          "nuts": "견과류", "honey": "꿀"}
CHOICES = {
    "exp": ("초보", "중급", "고급"),
    "time": ("상관없음", "15분 이내", "30분 이내"),
    "gender": ("", "여성", "남성", "기타"),
    "age": ("", "10대", "20대", "30대", "40대", "50대", "60대 이상"),
    "household": ("", "1인", "2인", "3인", "4인", "5인 이상"),
}
DEFAULT = {"name": "", "exp": "초보", "time": "상관없음", "gender": "", "age": "", "household": "",
           "diet": [], "allergy": [], "other": ""}


def validate_profile(value):
    if not isinstance(value, dict):
        raise InputError("프로필 형식을 확인해 주세요.")
    profile = {}
    for key, limit in (("name", 24), ("other", 140)):
        text = value.get(key, "")
        if not isinstance(text, str) or len(text.strip()) > limit:
            raise InputError(f"{'이름' if key == 'name' else '기타'}은 {limit}자까지 입력할 수 있어요.")
        profile[key] = text.strip()
    if not profile["name"]:
        raise InputError("이름을 입력해 주세요.")
    for key, choices in CHOICES.items():
        profile[key] = value.get(key, DEFAULT[key])
        if profile[key] not in choices:
            raise InputError("프로필에서 고를 수 없는 값이 있어요.")
    diets, allergies = value.get("diet", []), value.get("allergy", [])
    if not isinstance(diets, list) or any(item not in tuple(DIETS) for item in diets):
        raise InputError("식단은 목록에서 골라 주세요.")
    if not isinstance(allergies, list) or len(allergies) > 20 or any(
            not isinstance(item, str) or not 1 <= len(item.strip()) <= 30 for item in allergies):
        raise InputError("알레르기는 30자 이내로 20개까지 입력할 수 있어요.")
    profile["diet"] = list(dict.fromkeys(diets))
    profile["allergy"] = list(dict.fromkeys(item.strip() for item in allergies))
    return profile


def load_tags():
    """재료 → (확실히 든 것, 들어 있을 수 있는 것). 표가 없으면 모두 미분류로 봅니다."""
    try:
        rows = query_all("ingredient_tags", "canonical_name,contains,may_contain", "canonical_name")
    except RecipeStoreError:
        return {}
    tags = {}
    for row in rows:  # 띄어쓰기만 다른 이름은 합칩니다.
        contains, may_contain = tags.setdefault(exclusion_key(row["canonical_name"]), (set(), set()))
        contains.update(row["contains"])
        may_contain.update(row["may_contain"])
    return tags


class DietFilter:
    def __init__(self, profile):
        diets, allergies = profile.get("diet") or [], profile.get("allergy") or []
        self.avoid = set().union(*(DIETS.get(item, set()) for item in diets),
                                 {ALLERGIES[item] for item in allergies if item in ALLERGIES})
        self.words = [exclusion_key(item) for item in allergies if item not in ALLERGIES]
        self.active = bool(self.avoid or self.words)
        self.tags = load_tags() if self.avoid else {}

    def ingredient(self, *names):
        """재료 하나가 안 되는 이유와 확인이 필요한 이유."""
        keys = [exclusion_key(name) for name in names if name]
        blocked = [word for word in self.words if any(word in key for key in keys)]
        row = next((self.tags[key] for key in keys if key in self.tags), None)
        if not self.avoid:
            return blocked, []
        if row is None:
            return blocked, ["분류되지 않은 재료"]
        return blocked + [LABELS[item] for item in sorted(row[0] & self.avoid)], \
            [LABELS[item] for item in sorted(row[1] & self.avoid)]

    def check(self, recipe):
        """{'status': 'ok'|'unknown'|'blocked', 'reasons': ['새우젓(해산물)', …]}"""
        blocked, unknown = [], []
        if self.active:
            for item in recipe["ingredients"]:
                bad, maybe = self.ingredient(item.get("normalized_name"), item["name"])
                label = item.get("normalized_name") or item["name"]
                if bad:
                    blocked.append(f"{label}({', '.join(bad)})")
                elif maybe:
                    unknown.append(f"{label}({', '.join(maybe)})")
        reasons = list(dict.fromkeys(blocked or unknown))
        return {"status": "blocked" if blocked else "unknown" if unknown else "ok", "reasons": reasons}

    def named(self, recipe, dish_name):
        """사용자가 이 메뉴 이름을 직접 말했는지. 이때는 숨기지 않고 경고와 함께 보여 줍니다."""
        dish = normalize(dish_name or "")
        return bool(dish) and dish in {normalize(name) for name in [recipe["recipe_name"], *(recipe.get("aliases") or [])]}
