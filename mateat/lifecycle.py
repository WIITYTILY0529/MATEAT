"""Local append-only approval/revocation adapter; does not fetch or prove truth."""
from datetime import datetime, timezone
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from threading import Lock
from .models import VersionConflict


class ReviewRegistry:
    def __init__(self,path: Path, *, lazy=False):
        self.path=Path(path)
        self._initialized = False
        self._initialize_lock = Lock()
        if not lazy:
            self.initialize()

    def initialize(self):
        with self._initialize_lock:
            if self._initialized:
                return
            self.path.parent.mkdir(parents=True,exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS review_events (sequence INTEGER PRIMARY KEY AUTOINCREMENT, actor_id TEXT NOT NULL, request_id TEXT NOT NULL, identity TEXT NOT NULL, recipe_id TEXT NOT NULL, fingerprint TEXT NOT NULL, status TEXT NOT NULL, at TEXT NOT NULL, packet TEXT NOT NULL, UNIQUE(actor_id,request_id))")
            self._initialized = True

    def record(self,*,actor_id,request_id,recipe_id,fingerprint,status,packet):
        self.initialize()
        identity=hashlib.sha256(json.dumps([recipe_id,fingerprint,status,packet],ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.row_factory=sqlite3.Row;db.execute("BEGIN IMMEDIATE")
            old=db.execute("SELECT * FROM review_events WHERE actor_id=? AND request_id=?",(actor_id,request_id)).fetchone()
            if old:
                if old["identity"]!=identity:raise VersionConflict("검토 요청 ID가 다른 내용으로 재사용됐습니다.")
                return {k:old[k] for k in ("sequence","recipe_id","fingerprint","status","at")}
            at=datetime.now(timezone.utc).isoformat()
            cursor=db.execute("INSERT INTO review_events(actor_id,request_id,identity,recipe_id,fingerprint,status,at,packet) VALUES(?,?,?,?,?,?,?,?)",
                (actor_id,request_id,identity,recipe_id,fingerprint,status,at,json.dumps(packet,ensure_ascii=False)))
            return {"sequence":cursor.lastrowid,"recipe_id":recipe_id,"fingerprint":fingerprint,"status":status,"at":at}

    def latest(self,recipe_id):
        self.initialize()
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory=sqlite3.Row
            row=db.execute("SELECT sequence,recipe_id,fingerprint,status,at FROM review_events WHERE recipe_id=? ORDER BY sequence DESC LIMIT 1",(recipe_id,)).fetchone()
        return dict(row) if row else None

    def status(self,recipe_id,fingerprint):
        row=self.latest(recipe_id)
        return row["status"] if row and row["fingerprint"]==fingerprint else "not_registered_or_changed"

    def changes(self,recipe_id,original_fingerprint):
        self.initialize()
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory=sqlite3.Row
            rows=db.execute("SELECT e.* FROM review_events e JOIN (SELECT recipe_id,MAX(sequence) AS sequence FROM review_events WHERE recipe_id LIKE '@change:%' GROUP BY recipe_id) x ON e.sequence=x.sequence WHERE e.status='active'").fetchall()
        result=[]
        for row in rows:
            packet=json.loads(row['packet'])
            if packet.get('original_recipe_id')==recipe_id and row['fingerprint']==original_fingerprint:
                result.append({**packet,'event_key':row['recipe_id']})
        return result
