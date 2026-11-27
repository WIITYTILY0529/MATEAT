"""사용자별 서버 측 상태(냉장고, 대화 기록, 직전 후보)."""
import secrets
import threading
import time

from .fridge import DEFAULT_FRIDGE


class Session:
    """사용자 한 명의 서버 측 상태: 냉장고, 화면(메인/조리 중)별 대화 기록, 직전 후보."""

    MAX_TURNS = 4

    def __init__(self):
        self.fridge = dict(DEFAULT_FRIDGE)
        self.fridge_revision = 0
        self.fridge_lock = threading.Lock()
        self.turns = {}          # context → [[messages of one turn], ...]
        self.exclusions = {}     # context → set(재료)
        self.candidates = {}     # context → [{recipe_id, recipe_name}, ...]
        self.touched = time.monotonic()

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
