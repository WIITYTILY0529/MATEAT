"""사용자별 서버 측 상태(냉장고, 대화 기록, 직전 후보)."""
import secrets
import threading
import time
from datetime import datetime, timezone

from . import user_store
from .diet import DEFAULT, DietFilter
from .errors import InputError
from .fridge import DEFAULT_FRIDGE, list_fridge_items, preview_stock_changes
from .user_store import UserStoreError


class Session:
    """사용자 한 명의 서버 측 상태: 냉장고, 화면(메인/조리 중)별 대화 기록, 직전 후보."""

    MAX_TURNS = 4

    def __init__(self):
        self.fridge = dict(DEFAULT_FRIDGE)
        self.fridge_details = {}
        self.fridge_revision = 0
        self.fridge_lock = threading.RLock()
        self.fridge_request_id = None
        self.fridge_change = None
        self.purchase_receipts = {}
        self.recipe_search = None
        self.demo_chats = {}
        self.turns = {}          # context → [[messages of one turn], ...]
        self.exclusions = {}     # context → set(재료)
        self.candidates = {}     # context → [{recipe_id, recipe_name}, ...]
        self.touched = time.monotonic()
        self.auth = None         # 로그인하면 Supabase 토큰 {access, refresh, expires_at}
        self.demo = False
        self.auth_changed = False  # 로그인 유지 쿠키(refresh 토큰)를 다시 보내야 하는지
        self.profile = {}        # username, preferred_foods, disliked_ingredients
        self.preferences = {}    # 요리 유형 → 1~5점
        self.user_profile = dict(DEFAULT)  # 프로필 화면의 값(이름, 경험, 식단, 알레르기 등)
        self._diet = None
        self.design = {}         # 냉장고 꾸미기
        self.language = None     # 계정에 저장한 화면 언어('ko', 'en'). 고른 적이 없으면 None
        self.layout = {}         # 재료 → (선반, 순서)
        self.recipes = {}        # recipe_id → 레시피북 항목(요리 횟수, 저장, 별점, 메모, 즐겨찾기)
        self.speech_calls = 0     # 외부 음성 서비스(인식·합성)를 부른 횟수

    def switch_user(self, auth):
        """로그인·로그아웃. 이전 사용자의 냉장고와 대화가 남지 않게 비운 뒤 계정을 바꿉니다."""
        with self.fridge_lock:
            self.fridge = dict(DEFAULT_FRIDGE)
            self.fridge_details = {}
            self.fridge_revision = 0
            self.fridge_request_id = self.fridge_change = None
            self.purchase_receipts.clear()
            self.recipe_search = None
            self.demo_chats = {}
            self.turns, self.exclusions, self.candidates, self.profile = {}, {}, {}, {}
            self.preferences, self.recipes, self.design, self.layout = {}, {}, {}, {}
            self.user_profile, self._diet, self.language = dict(DEFAULT), None, None
            self.auth = auth
            self.demo = False
            self.auth_changed = True
            if auth:
                self.load()

    @property
    def signed_in(self):
        return bool(self.auth or self.demo)

    def start_demo(self):
        with self.fridge_lock:
            if self.auth:
                raise UserStoreError("로그아웃한 뒤 데모를 시작해 주세요.", 409)
            if self.demo:
                return
            self.switch_user(None)
            self.demo = True
            self.profile = {"username": "demo", "preferred_foods": ["감자전"], "disliked_ingredients": []}

    def token(self):
        """만료가 가까우면 refresh 토큰으로 새 토큰을 받습니다. 로그인이 끊겼으면 로그아웃 상태로 바꿉니다."""
        with self.fridge_lock:
            if self.auth and self.auth["expires_at"] - 60 < time.time():
                try:
                    self.auth = user_store.refresh(self.auth["refresh"])
                except UserStoreError as error:
                    if error.status == 401:
                        self.switch_user(None)
                    raise
                self.auth_changed = True
            return self.auth

    def load(self):
        """로그인한 사용자의 냉장고·선호를 DB에서 읽습니다. 다른 기기에서 바꾼 내용도 반영됩니다."""
        with self.fridge_lock:
            if self.auth:
                self.apply_state(user_store.rpc(self.token(), "my_state", {}))

    def apply_state(self, state):
        self.fridge = {item["name"]: (item["amount"], item["unit"]) for item in state["fridge"]}
        self.fridge_details = {item["name"]: {key: item.get(key) for key in ("created_at", "storage_location", "use_by")}
                               for item in state["fridge"]}
        self.fridge_revision = state["revision"]
        self.profile = {key: state[key] for key in ("username", "preferred_foods", "disliked_ingredients")}
        self.preferences = state.get("cuisine_preferences") or {}  # SQL을 다시 실행하기 전에는 없습니다.
        self.recipes = {row["recipe_id"]: row for row in state.get("recipes") or []}
        self.user_profile = {**DEFAULT, **(state.get("profile") or {})}
        self._diet = None
        self.design = state.get("fridge_design") or {}
        self.language = state.get("language")  # SQL을 다시 실행하기 전에는 없습니다.
        self.layout = {item["name"]: (item["shelf"], item["position"]) for item in state["fridge"]
                       if item.get("shelf") is not None}

    @property
    def diet(self):
        """알레르기·식단 필터. 분류표 조회가 있어 요청마다 한 번만 만듭니다."""
        if self._diet is None:
            self._diet = DietFilter(self.user_profile)
        return self._diet

    def save_profile(self, profile, preferred, disliked, cuisines):
        with self.fridge_lock:
            if self.demo:
                self.user_profile = profile
                self.profile.update(preferred_foods=preferred, disliked_ingredients=disliked)
                self.preferences = cuisines
                self._diet = None
                return
            self.apply_state(user_store.rpc(self.token(), "set_profile", {
                "p_profile": profile, "p_preferred_foods": preferred,
                "p_disliked_ingredients": disliked, "p_cuisines": cuisines,
            }))

    def save_design(self, design):
        if self.auth:
            user_store.rpc(self.token(), "set_fridge_design", {"p_design": design})
        self.design = design

    def save_language(self, language):
        """화면 언어. 게스트는 브라우저에만 저장하므로 여기서는 하는 일이 없습니다."""
        if self.auth:
            user_store.rpc(self.token(), "set_language", {"p_language": language})
        if self.signed_in:
            self.language = language

    def save_layout(self, layout):
        if self.auth:
            user_store.rpc(self.token(), "set_fridge_layout", {"p_layout": [
                {"name": name, "shelf": shelf, "position": position} for name, (shelf, position) in layout.items()]})
        self.layout = layout

    @property
    def favorites(self):
        return {recipe_id for recipe_id, row in self.recipes.items() if row["favorite"]}

    def complete_cooking(self, recipe_id, updated, save, rating, note):
        """쓴 재료를 반영하고 요리 횟수를 셉니다. 즐겨찾기에 넣을지 물어볼 차례면 True입니다."""
        if self.demo:
            if updated != self.fridge:
                self.commit_fridge(updated)
            now = datetime.now(timezone.utc).isoformat()
            row = self.recipes.setdefault(recipe_id, {"recipe_id": recipe_id, "cook_count": 0, "saved_at": None,
                                                      "favorite": False, "favorite_asked": False, "rating": None, "note": None})
            row.update(cook_count=row["cook_count"] + 1, last_cooked_at=now)
            if save:
                row.update(saved_at=row["saved_at"] or now, rating=rating, note=note)
            ask = row["cook_count"] >= 3 and not row["favorite"] and not row["favorite_asked"]
            row["favorite_asked"] |= ask
            return ask
        args = {"p_revision": self.fridge_revision, "p_recipe_id": recipe_id,
                "p_deletes": sorted(name for name in self.fridge if name not in updated),
                "p_save": save, "p_rating": rating, "p_note": note}
        changed = [{"name": name, "amount": amount, "unit": unit}
                   for name, (amount, unit) in updated.items() if self.fridge[name] != (amount, unit)]
        if changed:
            args["p_upserts"] = changed
        state = user_store.rpc(self.token(), "cook_complete", args)
        self.apply_state(state)
        return state["ask_favorite"]

    def mark_recipe(self, recipe_id, action):
        with self.fridge_lock:
            if self.demo:
                if recipe_id not in self.recipes and action != 'favorite':
                    return
                row = self.recipes.setdefault(recipe_id, {"recipe_id": recipe_id, "cook_count": 0, "saved_at": None,
                                                          "favorite": False, "favorite_asked": False, "rating": None, "note": None})
                row.update(favorite=(action == "favorite"), favorite_asked=True)
                if action == "remove":
                    row.update(saved_at=None, rating=None, note=None)
                return
            self.apply_state(user_store.rpc(self.token(), "recipe_mark", {"p_recipe_id": recipe_id, "p_action": action}))

    def save_preferences(self, scores):
        """요리 유형 선호도. 로그인했으면 DB에, 아니면 이 세션에만 저장합니다."""
        if self.auth:
            user_store.rpc(self.token(), "set_cuisine_preferences", {"p_preferences": scores})
        self.preferences = scores

    def fridge_items(self):
        return [{**row, **self.fridge_details.get(row["name"], {})} for row in list_fridge_items(fridge=self.fridge)]

    def commit_fridge(self, updated, *, details=None):
        """냉장고 변경을 저장합니다. 로그인했으면 DB에 바뀐 항목만 보내고, 아니면 이 세션에만 둡니다."""
        old = self.fridge
        details = details or {}
        if self.auth:
            self.fridge_revision = user_store.rpc(self.token(), "fridge_apply", {
                "p_revision": self.fridge_revision,
                "p_upserts": [{"name": name, "amount": amount, "unit": unit, **details.get(name, {})}
                              for name, (amount, unit) in updated.items() if old.get(name) != (amount, unit) or name in details],
                "p_deletes": [name for name in old if name not in updated],
            })
        else:
            self.fridge_revision += 1
        now = datetime.now(timezone.utc).isoformat()
        self.fridge_details = {name: {**(self.fridge_details.get(name, {}) if name in old else {"created_at": now}),
                                      **details.get(name, {})} for name in updated}
        self.fridge = updated

    def begin_fridge_request(self):
        # 새 채팅이 시작되면 이전 변경안은 폐기합니다. 늦게 끝난 모델 응답도 다시 만들 수 없습니다.
        with self.fridge_lock:
            self.fridge_change = None
            self.fridge_request_id = secrets.token_urlsafe(16)
            return self.fridge_request_id

    def propose_fridge_changes(self, request_id, context, changes):
        with self.fridge_lock:
            if request_id != self.fridge_request_id:
                raise InputError("이 요청은 만료됐어요. 냉장고 변경을 다시 요청해 주세요.")
            updated, lines = preview_stock_changes(self.fridge, changes)
            if not lines:
                raise InputError("현재 냉장고와 같아요. 바꿀 내용이 없어요.")
            self.fridge_change = (self.fridge_revision, updated, context)
            return "냉장고를 이렇게 바꿀까요?\n\n" + "\n".join(lines)

    def resolve_fridge_changes(self, request_id, decision):
        if not isinstance(request_id, str) or decision not in ("apply", "cancel"):
            raise InputError("냉장고 변경 확인 요청을 다시 확인해 주세요.")
        with self.fridge_lock:
            if request_id != self.fridge_request_id or self.fridge_change is None:
                raise UserStoreError("확인할 변경안이 없어요. 냉장고 변경을 다시 요청해 주세요.", 409)
            revision, updated, context = self.fridge_change
            if decision == "apply":
                if revision != self.fridge_revision:
                    self.fridge_change = None
                    raise UserStoreError("냉장고 재고가 바뀌었어요. 변경을 다시 요청해 주세요.", 409)
                self.commit_fridge(updated)
            self.fridge_change = None
            answer = "냉장고 변경을 적용했어요." if decision == "apply" else "냉장고 변경을 취소했어요."
            self.record(context, [{"role": "user", "content": "적용" if decision == "apply" else "취소"},
                                  {"role": "assistant", "content": answer}], (), ())
            return {"answer": answer, "items": self.fridge_items(),
                    "layout": {name: place for name, place in self.layout.items() if name in self.fridge}}

    def history(self, context):
        return [message for turn in self.turns.get(context, []) for message in turn]

    def record(self, context, turn, exclusions, candidates):
        turns = self.turns.setdefault(context, [])
        turns.append(turn)
        del turns[:-self.MAX_TURNS]
        self.exclusions.setdefault(context, set()).update(exclusions)
        if candidates:
            self.candidates[context] = [
                {"recipe_id": row["recipe_id"], "recipe_name": row["recipe_name"]} for row in candidates
            ][:5]


class SessionStore:
    def __init__(self, max_sessions=500, ttl_seconds=6 * 3600):
        self.max_sessions = max_sessions
        self.ttl = ttl_seconds
        self.sessions = {}
        self.lock = threading.Lock()

    def get(self, sid):
        """(sid, session, 새로 만들었는지)를 돌려줍니다."""
        now = time.monotonic()
        with self.lock:
            for key in [k for k, v in self.sessions.items() if now - v.touched > self.ttl]:
                del self.sessions[key]
            session = self.sessions.get(sid) if sid else None
            created = session is None
            if created:
                if len(self.sessions) >= self.max_sessions:
                    oldest = min(self.sessions, key=lambda k: self.sessions[k].touched)
                    del self.sessions[oldest]
                sid = secrets.token_urlsafe(16)
                session = self.sessions[sid] = Session()
            session.touched = now
            return sid, session, created


sessions = SessionStore()


def compact_turn(messages, answer, candidates):
    """다음 턴 문맥으로 쓸 수 있게 도구 결과를 줄여 저장합니다."""
    turn = []
    for message in messages:
        message = dict(message)
        if message["role"] == "tool" and len(message["content"]) > 1500:
            message["content"] = message["content"][:1500] + " …(생략)"
        turn.append(message)
    if not turn or turn[-1]["role"] != "assistant" or turn[-1].get("tool_calls"):
        summary = answer or ("후보: " + ", ".join(row["recipe_name"] for row in candidates) if candidates else "도구 결과를 표시했습니다.")
        turn.append({"role": "assistant", "content": summary})
    return turn
