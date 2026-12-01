"""요리 유형 선호도 입력 검증과 추천 점수."""
from .errors import InputError

CUISINES = ("한식", "양식", "중식", "일식", "기타")
NEUTRAL_SCORE = 3


def validate_preferences(value):
    if not isinstance(value, dict) or any(
        name not in CUISINES or type(score) is not int or not 1 <= score <= 5
        for name, score in value.items()
    ):
        raise InputError("요리 유형별 선호도는 1~5점으로 입력해 주세요.")
    return {name: value[name] for name in CUISINES if name in value}


def cuisine_score(cuisine, preferences):
    name = cuisine.strip() if isinstance(cuisine, str) else None
    return preferences.get(name, NEUTRAL_SCORE) if preferences and name in CUISINES else NEUTRAL_SCORE
