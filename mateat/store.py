"""Persistent local state; atomic turns, optimistic concurrency, idempotent requests."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Protocol, runtime_checkable
from threading import Lock

from .models import ChatResponse, Session, SessionNotFound, VersionConflict
from .boundaries import validated_effects


@runtime_checkable
class ConversationStore(Protocol):
    """DB-neutral contract; a teammate's adapter can replace local SQLite."""

    def create_session(self, user_id: str) -> Session: ...

    def get_session(self, session_id: str, user_id: str) -> Session: ...

    def replay(self, session_id: str, user_id: str, request_id: str, message: str) -> ChatResponse | None: ...

    def commit_turn(
        self, session: Session, expected_version: int, request_id: str,
        message: str, response: ChatResponse, effects: list[dict],
    ) -> ChatResponse:
        """Atomically check owner/version, deduplicate and commit state plus effects."""
        ...

    def list_saved(self, user_id: str) -> list[dict]: ...

    def list_feedback(self, user_id: str) -> list[dict]: ...


class StateStore:
    def __init__(self, path: str | Path, *, lazy=False):
        self.path = Path(path)
        self._initialized = False
        self._initialize_lock = Lock()
        if not lazy:
            self.initialize()

    def initialize(self):
        with self._initialize_lock:
            if self._initialized:
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
                db.executescript("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                    version INTEGER NOT NULL, state TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS sessions_owner ON sessions(user_id);
                CREATE TABLE IF NOT EXISTS turns (
                    session_id TEXT NOT NULL, request_id TEXT NOT NULL,
                    message TEXT NOT NULL, response TEXT NOT NULL,
                    PRIMARY KEY (session_id, request_id)
                );
                CREATE TABLE IF NOT EXISTS saved_recipes (
                    user_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    recipe_id TEXT NOT NULL, payload TEXT NOT NULL, updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, session_id, recipe_id)
                );
                CREATE TABLE IF NOT EXISTS feedback (
                    user_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    payload TEXT NOT NULL, updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, run_id)
                );
                CREATE TABLE IF NOT EXISTS cooking_runs (
                    user_id TEXT NOT NULL, run_id TEXT NOT NULL, session_id TEXT NOT NULL,
                    recipe TEXT NOT NULL, completed_at TEXT, provenance TEXT NOT NULL,
                    PRIMARY KEY(user_id,run_id)
                );
                """)
                # Older sessions have no trustworthy completion timestamp. Preserve only
                # their current completed snapshot, without inventing earlier run data.
                for sid, owner, state_json in db.execute('SELECT id,user_id,state FROM sessions').fetchall():
                    state = json.loads(state_json)
                    if state.get('cooking_status')=='completed' and state.get('cooking_run_id') and state.get('selected_recipe'):
                        db.execute('INSERT OR IGNORE INTO cooking_runs VALUES(?,?,?,?,NULL,?)',
                                   (owner,state['cooking_run_id'],sid,json.dumps(state['selected_recipe'],ensure_ascii=False),'legacy_current_session'))
            self._initialized = True

    @contextmanager
    def _connection(self):
        self.initialize()
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def create_session(self, user_id: str) -> Session:
        session = Session(user_id=user_id)
        with self._connection() as db:
            db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)", (
                session.id, user_id, session.version, session.model_dump_json(),
            ))
        return session

    def list_sessions(self, user_id: str, *, limit=20, cursor=None) -> dict:
        """Owned summaries in creation order; cursor is an owned opaque session ID."""
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError('Invalid history limit')
        with self._connection() as db:
            parameters = [user_id]
            condition = ''
            if cursor:
                anchor = db.execute('SELECT rowid FROM sessions WHERE id=? AND user_id=?', (cursor, user_id)).fetchone()
                if anchor is None:
                    raise ValueError('Invalid history cursor')
                condition = ' AND rowid < ?'
                parameters.append(anchor['rowid'])
            rows = db.execute('SELECT id,state FROM sessions WHERE user_id=?' + condition + ' ORDER BY rowid DESC LIMIT ?',
                              (*parameters, limit+1)).fetchall()
        items = []
        for row in rows[:limit]:
            session = Session.model_validate_json(row['state'])
            if session.user_id != user_id or session.id != row['id']:
                raise ValueError('Invalid stored session owner')
            items.append({'id': session.id, 'version': session.version, 'cooking_status': session.cooking_status,
                          'title': session.selected_recipe['title'][:200] if session.selected_recipe else '메뉴 탐색 대화',
                          'current_step_index': session.current_step_index})
        return {'items': items, 'next_cursor': items[-1]['id'] if len(rows) > limit else None, 'order':'creation_desc'}

    def get_session(self, session_id: str, user_id: str) -> Session:
        with self._connection() as db:
            row = db.execute("SELECT state FROM sessions WHERE id=? AND user_id=?", (session_id, user_id)).fetchone()
        if row is None:
            raise SessionNotFound()
        return Session.model_validate_json(row["state"])

    def replay(self, session_id: str, user_id: str, request_id: str, message: str) -> ChatResponse | None:
        self.get_session(session_id, user_id)
        with self._connection() as db:
            row = db.execute("SELECT message, response FROM turns WHERE session_id=? AND request_id=?", (session_id, request_id)).fetchone()
        if row is None:
            return None
        if row["message"] != message:
            raise VersionConflict("같은 request_id를 다른 메시지에 사용할 수 없습니다.")
        return ChatResponse.model_validate_json(row["response"])

    def commit_turn(
        self, session: Session, expected_version: int, request_id: str,
        message: str, response: ChatResponse, effects: list[dict],
    ) -> ChatResponse:
        """Persist side effects and state together, or persist neither."""
        effects=validated_effects(effects)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            owner=db.execute("SELECT user_id FROM sessions WHERE id=?",(session.id,)).fetchone()
            if owner is None or owner["user_id"]!=session.user_id:raise SessionNotFound()
            row = db.execute("SELECT message, response FROM turns WHERE session_id=? AND request_id=?", (session.id, request_id)).fetchone()
            if row is not None:
                if row["message"] != message:
                    raise VersionConflict("같은 request_id를 다른 메시지에 사용할 수 없습니다.")
                return ChatResponse.model_validate_json(row["response"])
            session.version = expected_version + 1
            cursor = db.execute(
                "UPDATE sessions SET version=?, state=? WHERE id=? AND user_id=? AND version=?",
                (session.version, session.model_dump_json(), session.id, session.user_id, expected_version),
            )
            if cursor.rowcount != 1:
                raise VersionConflict("세션이 변경됐습니다. 최신 상태를 조회하고 다시 요청해 주세요.")
            now = datetime.now(timezone.utc).isoformat()
            if response.kind=='completed' and session.cooking_status=='completed' and session.cooking_run_id:
                db.execute('INSERT OR IGNORE INTO cooking_runs VALUES(?,?,?,?,?,?)',
                           (session.user_id,session.cooking_run_id,session.id,json.dumps(session.selected_recipe,ensure_ascii=False),now,'recorded_completion'))
            for effect in effects:
                payload = effect["payload"]
                if effect["type"] == "save_recipe":
                    db.execute('DELETE FROM hidden_books WHERE user_id=? AND recipe_id=?',(session.user_id,payload['recipe']['id']))
                    db.execute("""
                        INSERT INTO saved_recipes VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(user_id, session_id, recipe_id)
                        DO UPDATE SET payload=excluded.payload, updated_at=excluded.updated_at
                    """, (session.user_id, session.id, payload["recipe"]["id"], json.dumps(payload, ensure_ascii=False), now))
                elif effect["type"] == "feedback":
                    db.execute("""
                        INSERT INTO feedback VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(user_id, run_id)
                        DO UPDATE SET payload=excluded.payload, updated_at=excluded.updated_at
                    """, (session.user_id, session.id, payload["cooking_run_id"], json.dumps(payload, ensure_ascii=False), now))
                elif effect['type'] == 'consume_stock':
                    from .workspace import consume_stock_effect
                    consume_stock_effect(db, session.user_id, payload)
                elif effect['type'] == 'set_workspace_fridge':
                    row=db.execute('SELECT state FROM user_workspaces WHERE user_id=?',(session.user_id,)).fetchone()
                    if row:
                        workspace=json.loads(row['state'])
                        workspace['fridgeOn']=payload['enabled']
                        db.execute('UPDATE user_workspaces SET version=version+1,state=? WHERE user_id=?',(json.dumps(workspace,ensure_ascii=False),session.user_id))
                else:
                    raise ValueError("Unknown persistence effect")
            db.execute("INSERT INTO turns VALUES (?, ?, ?, ?)", (session.id, request_id, message, response.model_dump_json()))
            if response.input_mode=='chat' and message.startswith('chat:v1:'):
                query=json.loads(message[len('chat:v1:'):])
                db.execute('INSERT INTO app_searches VALUES(?,?,?,?,1) ON CONFLICT(user_id,query) DO UPDATE SET first_at=COALESCE(first_at,excluded.first_at),last_at=excluded.last_at,count=count+1',(session.user_id,query,now,now))
        return response

    def list_cooking_runs(self, user_id, *, limit=20, cursor=None):
        if type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError('Invalid cooking history limit')
        with self._connection() as db:
            values=[user_id];where=''
            if cursor:
                anchor=db.execute('SELECT rowid FROM cooking_runs WHERE user_id=? AND run_id=?',(user_id,cursor)).fetchone()
                if anchor is None:raise SessionNotFound()
                where=' AND r.rowid < ?';values.append(anchor['rowid'])
            rows=db.execute('SELECT r.*,f.payload AS feedback FROM cooking_runs r LEFT JOIN feedback f ON f.user_id=r.user_id AND f.run_id=r.run_id WHERE r.user_id=?'+where+' ORDER BY r.rowid DESC LIMIT ?',(*values,limit+1)).fetchall()
        items=[{'run_id':r['run_id'],'session_id':r['session_id'],'title':json.loads(r['recipe'])['title'],
                'completed_at':r['completed_at'],'provenance':r['provenance'],
                'feedback':json.loads(r['feedback']) if r['feedback'] else None} for r in rows[:limit]]
        return {'items':items,'next_cursor':items[-1]['run_id'] if len(rows)>limit else None}

    def get_cooking_run(self, user_id, run_id):
        with self._connection() as db:
            row=db.execute('SELECT * FROM cooking_runs WHERE user_id=? AND run_id=?',(user_id,run_id)).fetchone()
            if row is None:raise SessionNotFound()
            feedback=db.execute('SELECT payload FROM feedback WHERE user_id=? AND run_id=?',(user_id,run_id)).fetchone()
        return {'run_id':row['run_id'],'session_id':row['session_id'],'recipe':json.loads(row['recipe']),
                'completed_at':row['completed_at'],'provenance':row['provenance'],
                'feedback':json.loads(feedback['payload']) if feedback else None}

    def list_saved(self, user_id: str) -> list[dict]:
        return self._list_records("saved_recipes", user_id)

    def list_feedback(self, user_id: str) -> list[dict]:
        return self._list_records("feedback", user_id)

    def _list_records(self, table: str, user_id: str) -> list[dict]:
        if table not in {"saved_recipes", "feedback"}:
            raise ValueError("Unknown record type")
        with self._connection() as db:
            rows = db.execute(
                f"SELECT session_id, payload, updated_at FROM {table} WHERE user_id=? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        return [{"session_id": r["session_id"], "updated_at": r["updated_at"], **json.loads(r["payload"])} for r in rows]
