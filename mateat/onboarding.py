"""First-use profile setup stored with the account's existing profile JSON."""
from .diet import DIETS, validate_profile
from .errors import InputError
from .user_store import preference_list, UserStoreError


INITIAL = {"step": 1, "draft": {}}
KEY = "mateat_onboarding"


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
