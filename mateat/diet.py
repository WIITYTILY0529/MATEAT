"""프로필 검증과 알레르기·식단 판단(mateat_mock.ingredient_tags)."""
import re
import base64
from .catalog import exclusion_key, exclusion_names, normalize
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


def preferred_minutes(value):
    match = re.fullmatch(r"([1-9][0-9]{0,3})분 이내", value) if isinstance(value, str) else None
    return int(match[1]) if match and int(match[1]) <= 1440 else None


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
        if profile[key] not in choices and not (key == 'time' and preferred_minutes(profile[key]) is not None):
            raise InputError("프로필에서 고를 수 없는 값이 있어요.")
    if 'time_options' in value:
        options = value['time_options']
        if not isinstance(options, list) or len(options)>20 or any(preferred_minutes(x) is None for x in options):
            raise InputError('직접 입력한 조리 시간은 1~1440분으로 20개까지 저장할 수 있어요.')
        profile['time_options'] = list(dict.fromkeys(options))
    if 'avatar' in value:
        avatar = value['avatar']
        if avatar is not None:
            if not isinstance(avatar,str) or not avatar.startswith('data:image/jpeg;base64,') or len(avatar)>33000:
                raise InputError('프로필 사진을 다시 선택해 주세요.')
            try:
                image = base64.b64decode(avatar.split(',',1)[1],validate=True)
            except (ValueError,base64.binascii.Error):
                raise InputError('프로필 사진을 다시 선택해 주세요.') from None
            if len(image)>24576 or not image.startswith(b'\xff\xd8\xff') or not image.endswith(b'\xff\xd9'):
                raise InputError('프로필 사진을 다시 선택해 주세요.')
        profile['avatar'] = avatar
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
        self.allergies = frozenset(allergies)
        self.allergy_tags = {ALLERGIES[item] for item in allergies if item in ALLERGIES}
        self.avoid = self.allergy_tags.union(*(DIETS.get(item, set()) for item in diets))
        self.words = [exclusion_key(item) for item in allergies if item not in ALLERGIES]
        self.active = bool(self.avoid or self.words)
        self.tags = load_tags() if self.avoid else {}
        self.allergy_exclusions = self.allergies | {
            name for name, (contains, possible) in self.tags.items()
            if self.allergy_tags & (contains | possible)
        }

    def ingredient(self, *names, allergy_only=False):
        """재료 하나가 안 되는 이유와 확인이 필요한 이유."""
        keys = [exclusion_key(name) for name in names if name]
        related = exclusion_names({"ingredients": [{"name": name} for name in names if name]}) if self.words else ()
        blocked = [word for word in self.words if word in related or any(word in key for key in keys)]
        avoid = self.allergy_tags if allergy_only else self.avoid
        if not avoid:
            return blocked, []
        rows = [self.tags[key] for key in keys if key in self.tags]
        if not rows:
            return blocked, ["분류되지 않은 재료"]
        contains = set().union(*(row[0] for row in rows))
        possible = set().union(*(row[1] for row in rows))
        return blocked + [LABELS[item] for item in sorted(contains & avoid)], \
            [LABELS[item] for item in sorted(possible & avoid)]

    def allows_ingredient_recommendation(self, name):
        if not self.allergies:
            return True
        names = exclusion_names({"ingredients": [{"name": name}]})
        return not self.allergy_exclusions & names and not any(self.ingredient(name, allergy_only=True))

    def allows_recommendation(self, recipe):
        """알레르기 조건이 있으면 가능 성분과 분류 미확인 재료도 추천에서 제외합니다."""
        if not self.allergies:
            return True
        ingredients = recipe.get("ingredients") or ()
        if not ingredients or self.allergy_exclusions & exclusion_names(recipe):
            return False
        return all(not any(self.ingredient(item.get("normalized_name"), item.get("name"),
                                           item.get("product_name"), allergy_only=True)) for item in ingredients)

    def check(self, recipe):
        """{'status': 'ok'|'unknown'|'blocked', 'reasons': ['새우젓(해산물)', …]}"""
        blocked, unknown = [], []
        if self.active:
            for item in recipe["ingredients"]:
                bad, maybe = self.ingredient(item.get("normalized_name"), item["name"], item.get("product_name"))
                label = item.get("normalized_name") or item["name"]
                if bad:
                    blocked.append(f"{label}({', '.join(bad)})")
                elif maybe:
                    unknown.append(f"{label}({', '.join(maybe)})")
        if not blocked and not unknown and not self.allows_recommendation(recipe):
            unknown.append("등록한 알레르기 성분 확인 필요")
        reasons = list(dict.fromkeys(blocked or unknown))
        return {"status": "blocked" if blocked else "unknown" if unknown else "ok", "reasons": reasons}

    def named(self, recipe, dish_name):
        """사용자가 이 메뉴 이름을 직접 말했는지. 이때는 숨기지 않고 경고와 함께 보여 줍니다."""
        dish = normalize(dish_name or "")
        return bool(dish) and dish in {normalize(name) for name in [recipe["recipe_name"], *(recipe.get("aliases") or [])]}
