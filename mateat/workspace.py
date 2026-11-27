"""Account-owned app settings, using the same SQLite transaction as agent turns."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import re
import unicodedata

from pydantic import Field, StrictBool, StrictInt, field_validator, model_validator

from .models import Contract, DomainError, Session, SessionNotFound, VersionConflict
from .quantities import convert


SYNONYMS = {'달걀':'계란','계란프라이':'계란','흰쌀밥':'밥','쌀밥':'밥','다진마늘':'마늘'}


def canonical(name):
    value = re.sub(r'\s+', '', unicodedata.normalize('NFKC', name)).casefold()
    return SYNONYMS.get(value, value)


def ingredient_id(name):
    return 'ing:' + hashlib.sha256(canonical(name).encode()).hexdigest()[:16]


class Design(Contract):
    c: StrictInt = Field(default=0, ge=0, le=7)
    p: str = Field(default='solid', pattern='^(solid|stripes|dots|stars)$')


class Profile(Contract):
    name: str = Field(default='메이트', min_length=1, max_length=24)
    exp: str = Field(default='초보', pattern='^(초보|중급|고급)$')
    pref: list[str] = Field(default_factory=list, max_length=30)
    diet: list[str] = Field(default_factory=list, max_length=10)
    allergy: list[str] = Field(default_factory=list, max_length=30)
    avail: list[str] = Field(default_factory=list, max_length=30)
    tools: list[str] = Field(default_factory=list, max_length=100)
    time: str = Field(default='상관없음', pattern='^(상관없음|15분 이내|30분 이내)$')
    other: str = Field(default='', max_length=140)
    saved: StrictBool = False

    @field_validator('name')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('이름을 입력해 주세요.')
        return value.strip()

    @field_validator('pref','diet','allergy','avail','tools')
    @classmethod
    def bounded_labels(cls, values):
        if any(not v.strip() or len(v)>80 for v in values):
            raise ValueError('항목은 1~80자로 입력해 주세요.')
        return list(dict.fromkeys(v.strip() for v in values))


class Stock(Contract):
    quantity: float = Field(ge=0, allow_inf_nan=False)
    unit: str = Field(min_length=1, max_length=20, pattern=r'\S')

    @field_validator('quantity', mode='before')
    @classmethod
    def numeric(cls, value):
        if isinstance(value, bool):
            raise ValueError('수량은 숫자여야 합니다.')
        return value


class Workspace(Contract):
    fridgeOn: StrictBool = False
    fridge: list[list[str]] = Field(default_factory=lambda:[[],[],[],[]], min_length=4, max_length=4)
    fridgeSample: StrictBool = False
    ext: Design = Field(default_factory=Design)
    int: Design = Field(default_factory=lambda:Design(c=1))
    profile: Profile = Field(default_factory=Profile)
    stock: dict[str,Stock] = Field(default_factory=dict, max_length=300)
    aliases: dict[str,str] = Field(default_factory=dict, max_length=100)

    @model_validator(mode='after')
    def unique_ingredients(self):
        names=[n for shelf in self.fridge for n in shelf]
        if len(names)>300 or any(not n.strip() or len(n)>80 for n in names):
            raise ValueError('재료는 총 300개까지, 이름은 1~80자까지 가능합니다.')
        keys=[canonical(n) for n in names]
        if len(keys)!=len(set(keys)):
            raise ValueError('같은 재료는 한 번만 등록해 주세요.')
        if any(len(k)>100 or len(v)>100 for k,v in self.aliases.items()):
            raise ValueError('재료 매핑 형식을 확인해 주세요.')
        allowed={self.aliases.get(ingredient_id(n),ingredient_id(n)) for n in names}
        if not set(self.stock)<=allowed:
            raise ValueError('냉장고에 등록한 재료의 수량만 저장할 수 있습니다.')
        if self.fridgeSample:
            raise ValueError('예시 재료는 계정 재고로 저장하지 않습니다.')
        return self


class WorkspaceEdit(Contract):
    request_id: str = Field(min_length=1,max_length=100)
    expected_version: StrictInt = Field(ge=0)
    state: Workspace


def schema(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS user_workspaces(user_id TEXT PRIMARY KEY, version INTEGER NOT NULL, state TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS workspace_requests(user_id TEXT, request_id TEXT, identity TEXT, response TEXT, PRIMARY KEY(user_id,request_id));
    CREATE TABLE IF NOT EXISTS active_sessions(user_id TEXT PRIMARY KEY, session_id TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS stock_consumptions(user_id TEXT, run_id TEXT, PRIMARY KEY(user_id,run_id));
    CREATE TABLE IF NOT EXISTS app_searches(user_id TEXT, query TEXT, first_at TEXT, last_at TEXT, count INTEGER NOT NULL, PRIMARY KEY(user_id,query));
    CREATE TABLE IF NOT EXISTS app_legacy(user_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS hidden_books(user_id TEXT, recipe_id TEXT, PRIMARY KEY(user_id,recipe_id));
    ''')


class WorkspaceStore:
    def __init__(self, store):
        self.store=store
        with store._connection() as db:
            schema(db)

    @staticmethod
    def seed(db, user_id):
        db.execute('INSERT OR IGNORE INTO user_workspaces VALUES(?,0,?)',(user_id,Workspace().model_dump_json()))

    def read(self,user_id):
        with self.store._connection() as db:
            self.seed(db,user_id)
            row=db.execute('SELECT * FROM user_workspaces WHERE user_id=?',(user_id,)).fetchone()
        return {'version':row['version'],'state':Workspace.model_validate_json(row['state']).model_dump(mode='json')}

    def change(self,user_id,request:WorkspaceEdit,*,mapping=False):
        identity=hashlib.sha256(request.state.model_dump_json().encode()).hexdigest()
        with self.store._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            self.seed(db,user_id)
            old=db.execute('SELECT * FROM workspace_requests WHERE user_id=? AND request_id=?',(user_id,request.request_id)).fetchone()
            if old:
                if old['identity']!=identity:
                    raise VersionConflict('같은 저장 요청 ID의 내용이 달라졌습니다.')
                return json.loads(old['response'])
            current=db.execute('SELECT * FROM user_workspaces WHERE user_id=?',(user_id,)).fetchone()
            if current['version']!=request.expected_version:
                raise VersionConflict('다른 화면에서 정보가 변경됐습니다. 최신 정보를 다시 불러와 주세요.')
            aliases=json.loads(current['state']).get('aliases',{})
            if not mapping and request.state.aliases!=aliases:
                raise DomainError('재료 연결은 별도의 확인 절차를 이용해 주세요.')
            response={'version':current['version']+1,'state':request.state.model_dump(mode='json')}
            db.execute('UPDATE user_workspaces SET version=?,state=? WHERE user_id=?',(response['version'],request.state.model_dump_json(),user_id))
            db.execute('INSERT INTO workspace_requests VALUES(?,?,?,?)',(user_id,request.request_id,identity,json.dumps(response,ensure_ascii=False)))
        return response

    def active(self,user_id):
        with self.store._connection() as db:
            row=db.execute('SELECT session_id FROM active_sessions WHERE user_id=?',(user_id,)).fetchone()
        return row['session_id'] if row else None

    def activate(self,user_id,session_id):
        self.store.get_session(session_id,user_id)
        with self.store._connection() as db:
            db.execute('INSERT INTO active_sessions VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET session_id=excluded.session_id',(user_id,session_id))

    def create_session(self,user_id,request_id=None):
        with self.store._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            if request_id is None:
                current=db.execute('SELECT session_id FROM active_sessions WHERE user_id=?',(user_id,)).fetchone()
                if current:
                    row=db.execute('SELECT state FROM sessions WHERE id=? AND user_id=?',(current['session_id'],user_id)).fetchone()
                    if row: return Session.model_validate_json(row['state'])
            else:
                key='new-session:'+request_id
                old=db.execute('SELECT response FROM workspace_requests WHERE user_id=? AND request_id=?',(user_id,key)).fetchone()
                if old:
                    session_id=json.loads(old['response'])['session_id']
                    row=db.execute('SELECT state FROM sessions WHERE id=? AND user_id=?',(session_id,user_id)).fetchone()
                    if row: return Session.model_validate_json(row['state'])
            session=Session(user_id=user_id,use_fridge=False)
            db.execute('INSERT INTO sessions VALUES(?,?,?,?)',(session.id,user_id,session.version,session.model_dump_json()))
            db.execute('INSERT INTO active_sessions VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET session_id=excluded.session_id',(user_id,session.id))
            if request_id is not None:
                db.execute('INSERT INTO workspace_requests VALUES(?,?,?,?)',(user_id,key,'new-session',json.dumps({'session_id':session.id})))
            return session

    def search(self,user_id,query):
        now=datetime.now(timezone.utc).isoformat()
        with self.store._connection() as db:
            db.execute('INSERT INTO app_searches VALUES(?,?,?,?,1) ON CONFLICT(user_id,query) DO UPDATE SET last_at=excluded.last_at,count=count+1',(user_id,query,now,now))

    def searches(self,user_id):
        with self.store._connection() as db:
            rows=db.execute('SELECT * FROM app_searches WHERE user_id=? ORDER BY last_at DESC LIMIT 50',(user_id,)).fetchall()
        return [dict(q=r['query'],d=r['last_at'],first_at=r['first_at'],count=r['count']) for r in rows]

    def delete_search(self,user_id,query=None):
        with self.store._connection() as db:
            if query is None: db.execute('DELETE FROM app_searches WHERE user_id=?',(user_id,))
            else: db.execute('DELETE FROM app_searches WHERE user_id=? AND query=?',(user_id,query))

    def legacy(self,user_id):
        with self.store._connection() as db:
            row=db.execute('SELECT payload FROM app_legacy WHERE user_id=?',(user_id,)).fetchone()
        return json.loads(row['payload']) if row else None


def consume_stock_effect(db,user_id,payload):
    if db.execute('SELECT 1 FROM stock_consumptions WHERE user_id=? AND run_id=?',(user_id,payload['run_id'])).fetchone():
        raise DomainError('이 조리의 재료 수량은 이미 차감했습니다.')
    row=db.execute('SELECT * FROM user_workspaces WHERE user_id=?',(user_id,)).fetchone()
    if row is None:
        raise DomainError('냉장고를 먼저 저장해 주세요.')
    state=json.loads(row['state'])
    seen=set()
    for demand in payload['items']:
        key=demand['ingredient_id']
        if key in seen: raise DomainError('같은 재료를 중복 차감할 수 없습니다.')
        seen.add(key)
        stock=state['stock'].get(key)
        if stock is None: raise DomainError('수량이 미상인 재료는 차감할 수 없습니다.')
        quantity=convert(demand['quantity'],demand['unit'],stock['unit'])
        if quantity is None or quantity>Decimal(str(stock['quantity'])):
            raise DomainError('단위를 비교할 수 없거나 보유 수량이 부족합니다.')
        state['stock'][key]['quantity']=float(Decimal(str(stock['quantity']))-quantity)
    Workspace.model_validate(state)
    db.execute('UPDATE user_workspaces SET version=version+1,state=? WHERE user_id=?',(json.dumps(state,ensure_ascii=False),user_id))
    db.execute('INSERT INTO stock_consumptions VALUES(?,?)',(user_id,payload['run_id']))
