"""First-use profile setup stored with the account's existing profile JSON."""
from .diet import validate_profile
from .errors import InputError
from .user_store import preference_list, UserStoreError


INITIAL = {"step": 1, "draft": {}}
KEY = "mateat_onboarding"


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

        profile = dict(session.user_profile)
        name = draft.get("name", "")
        if not isinstance(name, str) or len(name.strip()) > 24:
            raise InputError("이름은 24자까지 입력할 수 있어요.")
        if not name.strip() and action not in ("pause", "skip"):
            raise InputError("이름을 입력해 주세요.")
        clean = validate_profile({**profile, **{key: draft[key] for key in ("exp", "time", "diet", "allergy", "other") if key in draft},
                                  "name": name.strip() or session.profile["username"]})
        liked = preference_list(draft.get("pref", []), "좋아하는 요리")
        available = preference_list(draft.get("avail", []), "보유 재료")
        if action == "skip" or (action == "next" and step == 4):
            profile.update(clean, available_ingredients=available)
            profile[KEY] = None
        else:
            next_step = step + (1 if action == "next" else -1 if action == "back" else 0)
            answers = {key: clean[key] for key in ("diet", "allergy", "other")}
            answers.update(name=name.strip(), pref=liked, avail=available)
            for key in ("exp", "time"):
                if key in draft:
                    answers[key] = clean[key]
            answers["none"] = {key: draft.get("none", {}).get(key) is True for key in ("diet", "allergy")} if isinstance(draft.get("none"), dict) else {}
            profile[KEY] = {"step": next_step, "draft": answers}
            liked = session.profile["preferred_foods"]
        session.save_profile(profile, liked, session.profile["disliked_ingredients"], session.preferences)
