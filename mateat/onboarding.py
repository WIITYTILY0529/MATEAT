"""First-use profile setup stored with the account's existing profile JSON."""
from datetime import datetime, timedelta, timezone

from .diet import DIETS, validate_profile
from .errors import InputError
from .fridge import DEFAULT_FRIDGE, stock_name
from .user_store import preference_list, UserStoreError


INITIAL = {"step": 1, "draft": {}}
KEY = "mateat_onboarding"
INITIAL_AMOUNTS = {**DEFAULT_FRIDGE, "스팸": (200, "g")}
# 등록일로부터 표시하는 확인 일정. 구매일이나 제품 표시 날짜는 가입할 때 알 수 없습니다.
FRIDGE_REVIEW_DAYS = {"밥": 1, "계란": 7, "김치": 7, "두부": 2, "양파": 7, "스팸": 0}


def seed_fridge(session, available):
    today = datetime.now(timezone(timedelta(hours=9))).date()
    updated = dict(session.fridge)
    review_dates = {}
    for name in available:
        default_name = stock_name(INITIAL_AMOUNTS, name)
        item_name = stock_name(updated, default_name)
        if item_name not in updated:
            updated[item_name] = INITIAL_AMOUNTS.get(default_name, (1, "개"))
        if not session.fridge_details.get(item_name, {}).get("use_by"):
            days = FRIDGE_REVIEW_DAYS.get(default_name, 0)
            review_dates[item_name] = (today + timedelta(days=days)).isoformat()
    if updated != session.fridge:
        session.commit_fridge(updated)
        session.load()  # 데이터베이스가 부여한 추가 시각으로 확인 일정을 해당 재고에 연결합니다.
    return {
        name: {"date": date, "created_at": session.fridge_details[name]["created_at"]}
        for name, date in review_dates.items()
        if session.fridge_details.get(name, {}).get("created_at")
    }


def restriction_choices(value):
    return {key: value.get(key) is True for key in ("diet", "allergy")} if isinstance(value, dict) else {}


def pending_setup(session):
    if not session.auth:
        return None
    if KEY in session.user_profile:
        return session.user_profile[KEY]
    # This opt-in flag controls the welcome screen only, never who can access data.
    return INITIAL if session.auth.get("new_profile_setup") else None


def save_setup(session, data):
    if not session.auth:
        raise UserStoreError("로그인한 뒤 저장할 수 있어요.", 401)
    if not isinstance(data, dict) or not isinstance(data.get("draft"), dict):
        raise InputError("프로필 입력을 확인해 주세요.")
    with session.fridge_lock:
        current = pending_setup(session)
        if current is None:
            return
        step, action, draft = data.get("step"), data.get("action"), data["draft"]
        if type(step) is not int or step != current["step"]:
            raise UserStoreError("설정이 바뀌었어요. 화면을 새로고침해 주세요.", 409)
        if action not in ("next", "back", "pause", "skip") or (action == "back" and step == 1):
            raise InputError("프로필 설정 단계를 확인해 주세요.")
        if action == "skip":
            draft = current["draft"]

        profile = dict(session.user_profile)
        name = draft.get("name", "")
        if not isinstance(name, str) or len(name.strip()) > 24:
            raise InputError("이름은 24자까지 입력할 수 있어요.")
        if not name.strip() and action == "next" and step == 1:
            raise InputError("이름을 입력해 주세요.")
        diets = preference_list(draft.get("diet", []), "식단 제한")
        clean = validate_profile({**profile, **{key: draft[key] for key in ("exp", "time", "time_options", "allergy", "other") if key in draft},
                                  "diet": [diet for diet in diets if diet in DIETS],
                                  "name": name.strip() or session.profile["username"]})
        liked = preference_list(draft.get("pref", []), "좋아하는 요리")
        available = preference_list(draft.get("avail", []), "보유 재료")
        none = restriction_choices(draft.get("none"))
        if action in ("next", "skip") and step == 4:
            profile.update(clean, available_ingredients=available, custom_diet=[diet for diet in diets if diet not in DIETS])
            profile["restriction_choices"] = none
            if action == "next" and available:
                profile["onboarding_fridge_review_dates"] = seed_fridge(session, available)
            profile[KEY] = None
        else:
            next_step = step + (1 if action in ("next", "skip") else -1 if action == "back" else 0)
            answers = {key: clean[key] for key in ("allergy", "other")}
            answers.update(name=name.strip(), diet=diets, pref=liked, avail=available)
            for key in ("exp", "time", "time_options"):
                if key in draft:
                    answers[key] = clean[key]
            answers["none"] = none
            profile[KEY] = {"step": next_step, "draft": answers, "resume_on_login": action == "pause"}
            liked = session.profile["preferred_foods"]
        session.save_profile(profile, liked, session.profile["disliked_ingredients"], session.preferences)
