"""Same-origin API for the prototype UI, with account-owned agent state."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from threading import RLock
from typing import Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import Field, StrictBool, StrictInt

from integration_service import IntegrationService, runtime_settings
from mateat.auth import AuthenticatedActor, AuthenticationConfiguration, AuthenticationRequired, LocalTokenAuthenticator
from mateat.commands import ActionRequest
from mateat.deployment import has_persistent_mount
from mateat.miwork_auth import MiWorkJWTAuthenticator
from mateat.models import ChatRequest, ConfigurationError, Contract, DomainError, ModelUnavailable, RecipeDetail, SessionNotFound, VersionConflict
from mateat.quality import ReviewRequest, SourceReview, fingerprint
from mateat.quantities import convert, plan_quantities
from mateat.v3 import to_v3
from mateat.v3_tools import review_errors
from mateat.workspace import Workspace, WorkspaceEdit, ingredient_id
from recipe_store import RecipeStoreError

FRONTEND=Path(__file__).with_name('frontend')


class ChatInput(Contract):
    question: str = Field(min_length=1,max_length=1200)
    request_id: str = Field(min_length=1,max_length=100)
    expected_version: StrictInt = Field(ge=0)
    session_id: str = Field(min_length=1,max_length=100)


class ChoiceInput(Contract):
    choice_token: str = Field(min_length=1,max_length=100)
    candidate: StrictInt = Field(ge=1)
    request_id: str = Field(min_length=1,max_length=100)
    expected_version: StrictInt = Field(ge=0)
    session_id: str = Field(min_length=1,max_length=100)


class ActionInput(ActionRequest):
    expected_version: StrictInt = Field(ge=0)
    session_id: str = Field(min_length=1,max_length=100)


class NewInput(Contract):
    request_id: str = Field(min_length=1,max_length=100)


class ImportInput(Contract):
    request_id: str = Field(min_length=1,max_length=100)
    expected_version: StrictInt = Field(ge=0)
    confirmed_owner: StrictBool
    state: Workspace
    book: list[dict] = Field(default_factory=list,max_length=100)
    cooked: list[dict] = Field(default_factory=list,max_length=100)
    searches: list[str] = Field(default_factory=list,max_length=50)


class ChangeReviewInput(Contract):
    request_id: str = Field(min_length=1,max_length=100)
    original_recipe_id: str = Field(min_length=1,max_length=200)
    kind: Literal['skip','substitute']
    ingredient_id: str = Field(min_length=1,max_length=200)
    replacement_ingredient_id: str | None = Field(default=None,min_length=1,max_length=200)
    recipe: RecipeDetail
    source_review: SourceReview


class MappingInput(Contract):
    request_id: str = Field(min_length=1,max_length=100)
    expected_version: StrictInt = Field(ge=0)
    name: str = Field(min_length=1,max_length=80)
    target_id: str = Field(min_length=1,max_length=100)
    confirmed: StrictBool


class ReviewInput(Contract):
    request_id: str = Field(min_length=1,max_length=100)
    packet: ReviewRequest


class RevokeInput(Contract):
    request_id: str = Field(min_length=1,max_length=100)
    reason: str = Field(min_length=1,max_length=500)


def create_app(settings=None,service=None,authenticator=None):
    settings=settings or runtime_settings()
    app=FastAPI(title='MATEat',docs_url=None,redoc_url=None)
    app.state.service=service
    lock=RLock()
    authentication=authenticator or (MiWorkJWTAuthenticator(settings) if settings.auth_mode=='miwork_jwt' else LocalTokenAuthenticator(settings))

    @app.middleware('http')
    async def boundaries(request,call_next):
        if request.url.path=='/_vibehub/access/callback':
            return await call_next(request)
        length=request.headers.get('Content-Length')
        if length and (not length.isdigit() or int(length)>160000):
            return JSONResponse({'error':'요청 크기가 너무 큽니다.'},status_code=413)
        # Bound streamed/chunked requests too, before JSON parsing or model calls.
        if request.method in {'POST','PUT','PATCH'}:
            chunks=[];size=0
            async for chunk in request.stream():
                size+=len(chunk)
                if size>160000: return JSONResponse({'error':'요청 크기가 너무 큽니다.'},status_code=413)
                chunks.append(chunk)
            request._body=b''.join(chunks)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request,error):
        return JSONResponse({'error':'입력 형식을 확인해 주세요. 목록을 새로 불러온 뒤 다시 시도할 수 있어요.'},status_code=422)

    def error_handler(status):
        async def handler(request,error):
            return JSONResponse({'error':str(error) if status in {409,422} else '요청을 처리할 수 없습니다. 연결 상태를 확인해 주세요.'},status_code=status)
        return handler
    for kind,status in [(DomainError,422),(VersionConflict,409),(SessionNotFound,404),(ModelUnavailable,503),(ConfigurationError,503),(RecipeStoreError,502)]:
        app.add_exception_handler(kind,error_handler(status))

    @app.exception_handler(HTTPException)
    async def http_error(request,error):
        return JSONResponse({'error':error.detail},status_code=error.status_code)

    def actor(request:Request):
        token=request.cookies.get(settings.jwt_cookie_name) if settings.auth_mode=='miwork_jwt' else request.headers.get('Authorization','').removeprefix('Bearer ') or None
        try: person=AuthenticatedActor.model_validate(authentication.authenticate(token))
        except AuthenticationConfiguration: raise HTTPException(503,'서버의 학교 계정 연결 설정을 확인해 주세요.') from None
        except (AuthenticationRequired,ValueError): raise HTTPException(401,'로그인이 필요합니다. 학교 플랫폼에서 앱을 다시 열어 주세요.') from None
        if request.method not in {'GET','HEAD','OPTIONS'}:
            expected=settings.public_origin or str(request.base_url).rstrip('/')
            if request.headers.get('X-MATEAT-Request')!='1' or request.headers.get('Origin') not in {None,expected} or request.headers.get('Sec-Fetch-Site')=='cross-site':
                raise HTTPException(403,'앱 화면에서 다시 요청해 주세요.')
        return person

    def connected(person=Depends(actor)):
        if not has_persistent_mount(settings.persistent_storage_path):
            raise HTTPException(503,'개인 자료를 보관할 저장공간이 아직 연결되지 않았습니다. 관리자가 앱 데이터 저장공간을 연결해야 합니다.')
        with lock:
            if app.state.service is None: app.state.service=IntegrationService(settings)
        return app.state.service

    @app.get('/healthz')
    @app.get('/health')
    def health(): return {'ok':True}

    @app.get('/')
    def index():
        ancestors=settings.hub_origin or "'none'"
        csp="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors "+ancestors
        return FileResponse(FRONTEND/'index.html',media_type='text/html',headers={'Content-Security-Policy':csp})

    for route,name,mime in [('/app.js','app.js','text/javascript'),('/styles.css','styles.css','text/css'),('/logo.png','logo.png','image/png')]:
        def asset_factory(filename,media):
            def asset(): return FileResponse(FRONTEND/filename,media_type=media)
            return asset
        app.add_api_route(route,asset_factory(name,mime),methods=['GET'])

    @app.get('/api/status')
    def status():
        provided=app.state.service.agent.model if app.state.service is not None else None
        ready=settings.llm_ready or provided is not None
        return {'status':'ready' if ready else 'model_unavailable','auth_mode':settings.auth_mode,
                'persistence_ready':has_persistent_mount(settings.persistent_storage_path),'model_ready':ready,'test_mode':getattr(provided,'mode',None)=='test_double',
                'agent_integrated':True,'recipe_count':None}

    @app.get('/api/session')
    def snapshot(person=Depends(actor),svc=Depends(connected)):
        return svc.snapshot(person.user_id)

    @app.get('/api/recipes')
    def recipes(person=Depends(actor),svc=Depends(connected)):
        from mateat.models import Intent,Session
        state=svc.active(person.user_id).model_copy(deep=True)
        state.use_fridge=svc.workspace.read(person.user_id)['state']['fridgeOn']
        result=svc.agent.tools._search(Intent(action='search',include_missing=True),state)
        return {'recipes':[to_v3(svc.repository.get_recipe_view(r['recipe_id'],user_id=person.user_id,use_fridge=state.use_fridge)) for r in result.data['recipes']],
                'filter_log':result.data['blocked'],'invalid_count':svc.repository.invalid_count,'ranking_mode':'baseline','weights_applied':False}

    @app.get('/api/options')
    def options(person=Depends(actor),svc=Depends(connected)):
        tools={t['id']:t['name'] for recipe in svc.repository.all() for t in recipe['cooking_tools']}
        return {'tools':[{'id':k,'name':v} for k,v in tools.items()],'ingredients':svc.repository.get_ingredient_catalog()}

    @app.post('/api/chat')
    def chat(payload:ChatInput,person=Depends(actor),svc=Depends(connected)):
        if svc.agent.model is None: raise HTTPException(503,'학교 AI 연결이 아직 준비되지 않았습니다. 추천 목록과 조리 버튼은 사용할 수 있어요.')
        response=svc.agent.chat(person.user_id,payload.session_id,ChatRequest(message=payload.question,request_id=payload.request_id,expected_version=payload.expected_version))
        return svc.packet(person.user_id,response)

    @app.post('/api/actions')
    def action(payload:ActionInput,person=Depends(actor),svc=Depends(connected)):
        response=svc.agent.action(person.user_id,payload.session_id,ActionRequest.model_validate(payload.model_dump(exclude={'session_id'})))
        return svc.packet(person.user_id,response)

    @app.post('/api/select')
    def choose(payload:ChoiceInput,person=Depends(actor),svc=Depends(connected)):
        state=svc.store.get_session(payload.session_id,person.user_id)
        request=ActionRequest(command={'action':'select','recommendation_number':payload.candidate},request_id=payload.request_id,expected_version=payload.expected_version)
        # A retry after a committed choice can replay even though its token expired.
        identity='action:v1:'+json.dumps(request.command.model_dump(mode='json'),sort_keys=True,ensure_ascii=False,separators=(',',':'))
        replay=svc.store.replay(state.id,person.user_id,payload.request_id,identity)
        if replay: return svc.packet(person.user_id,replay)
        if not state.choice_token or payload.choice_token!=state.choice_token: raise HTTPException(409,'선택 목록이 만료됐습니다. 다시 검색해 주세요.')
        return svc.packet(person.user_id,svc.agent.action(person.user_id,state.id,request))

    @app.post('/api/reset')
    def reset(payload:NewInput,person=Depends(actor),svc=Depends(connected)):
        svc.workspace.create_session(person.user_id,payload.request_id)
        return svc.snapshot(person.user_id)

    @app.put('/api/workspace')
    def workspace(payload:WorkspaceEdit,person=Depends(actor),svc=Depends(connected)):
        result=svc.workspace.change(person.user_id,payload)
        return svc.workspace_packet(result)

    @app.get('/api/sessions')
    def sessions(person=Depends(actor),svc=Depends(connected)):
        return svc.store.list_sessions(person.user_id,limit=50)

    @app.post('/api/sessions/{session_id}/resume')
    def resume(session_id:str,person=Depends(actor),svc=Depends(connected)):
        svc.workspace.activate(person.user_id,session_id)
        return svc.snapshot(person.user_id)

    @app.get('/api/history/{run_id}')
    def history(run_id:str,person=Depends(actor),svc=Depends(connected)):
        run=svc.store.get_cooking_run(person.user_id,run_id)
        run['recipe']=to_v3(run['recipe'])
        return run

    @app.get('/api/quantities')
    def quantities(servings:int,person=Depends(actor),svc=Depends(connected)):
        state=svc.active(person.user_id)
        recipe=svc.agent.tools._selected(state)
        svc.agent.tools._guard_recipe(state,recipe)
        try: return plan_quantities(recipe,svc.repository.get_user_context(person.user_id)['pantry'] if state.use_fridge else None,servings=servings)
        except ValueError: raise HTTPException(422,'기준 인분·수량·단위가 없는 자료는 계산할 수 없습니다.') from None

    @app.delete('/api/searches')
    def clear_searches(query:str|None=None,person=Depends(actor),svc=Depends(connected)):
        svc.workspace.delete_search(person.user_id,query)
        return {'searches':svc.workspace.searches(person.user_id)}

    @app.delete('/api/book/{recipe_id}')
    def delete_book(recipe_id:str,person=Depends(actor),svc=Depends(connected)):
        with svc.store._connection() as db: db.execute('INSERT OR IGNORE INTO hidden_books VALUES(?,?)',(person.user_id,recipe_id))
        return svc.snapshot(person.user_id)

    @app.post('/api/map-ingredient')
    def mapping(payload:MappingInput,person=Depends(actor),svc=Depends(connected)):
        if not payload.confirmed: raise HTTPException(422,'재료 연결을 직접 확인해 주세요.')
        state=svc.workspace.read(person.user_id)['state']
        if payload.name not in [n for shelf in state['fridge'] for n in shelf]: raise HTTPException(422,'내 냉장고의 재료를 선택해 주세요.')
        if payload.target_id not in {i['id'] for i in svc.repository.get_ingredient_catalog()}: raise HTTPException(422,'등록된 표준 재료를 선택해 주세요.')
        old=ingredient_id(payload.name)
        old=state['aliases'].get(old,old)
        state['aliases'][ingredient_id(payload.name)]=payload.target_id
        quantity=state['stock'].pop(old,None)
        if quantity:
            target=state['stock'].get(payload.target_id)
            if target:
                converted=convert(quantity['quantity'],quantity['unit'],target['unit'])
                if converted is None: raise HTTPException(422,'단위가 달라 수량을 합칠 수 없습니다.')
                target['quantity']+=float(converted)
            else: state['stock'][payload.target_id]=quantity
        request=WorkspaceEdit(request_id=payload.request_id,expected_version=payload.expected_version,state=Workspace.model_validate(state))
        return svc.workspace_packet(svc.workspace.change(person.user_id,request,mapping=True))

    @app.post('/api/import')
    def import_local(payload:ImportInput,person=Depends(actor),svc=Depends(connected)):
        if not payload.confirmed_owner: raise HTTPException(422,'이 기기의 자료가 본인 것인지 확인해 주세요.')
        clean_book=[]
        for row in payload.book:
            key=row.get('recipe_id')
            svc.repository.get_recipe(key)
            clean_book.append({'recipe_id':key,'date':None,'rating':0,'note':str(row.get('note',''))[:200],'provenance':'legacy_import'})
        clean_cooked=[{'recipe_name':str(row.get('recipe_name',''))[:200],'date':None,'rating':0,'note':str(row.get('note',''))[:200],
                       'provenance':'legacy_import','legacy':True} for row in payload.cooked]
        if any(not q.strip() or len(q)>1200 for q in payload.searches): raise HTTPException(422,'가져올 검색어의 길이를 확인해 주세요.')
        identity=json.dumps(payload.model_dump(mode='json'),sort_keys=True,ensure_ascii=False)
        with svc.store._connection() as db:
            db.execute('BEGIN IMMEDIATE')
            old=db.execute('SELECT * FROM workspace_requests WHERE user_id=? AND request_id=?',(person.user_id,'import:'+payload.request_id)).fetchone()
            if old:
                if old['identity']!=identity: raise VersionConflict('가져오기 요청 내용이 변경됐습니다.')
            else:
                svc.workspace.seed(db,person.user_id)
                current=db.execute('SELECT version FROM user_workspaces WHERE user_id=?',(person.user_id,)).fetchone()
                if current['version']!=0 or payload.expected_version!=0 or db.execute('SELECT 1 FROM app_legacy WHERE user_id=?',(person.user_id,)).fetchone():
                    raise VersionConflict('이미 서버 자료가 있습니다. 자동으로 덮어쓰지 않습니다.')
                if payload.state.aliases: raise DomainError('가져온 자료의 재료 연결은 다시 확인해 주세요.')
                db.execute('UPDATE user_workspaces SET version=1,state=? WHERE user_id=?',(payload.state.model_dump_json(),person.user_id))
                db.execute('INSERT INTO app_legacy VALUES(?,?)',(person.user_id,json.dumps({'book':clean_book,'cooked':clean_cooked},ensure_ascii=False)))
                for query in dict.fromkeys(payload.searches):
                    db.execute('INSERT OR IGNORE INTO app_searches VALUES(?,?,NULL,NULL,0)',(person.user_id,query.strip()))
                db.execute('INSERT INTO workspace_requests VALUES(?,?,?,?)',(person.user_id,'import:'+payload.request_id,identity,'{}'))
        return svc.snapshot(person.user_id)

    @app.post('/api/reviews/changes')
    def register_change(payload:ChangeReviewInput,person=Depends(actor),svc=Depends(connected)):
        if 'reviewer' not in person.roles: raise HTTPException(403,'검토 권한이 필요합니다.')
        original=svc.repository.get_recipe(payload.original_recipe_id)
        if not svc.agent.tools.reviewed(original): raise HTTPException(422,'먼저 원본 레시피의 검토 승인이 필요합니다.')
        recipe=payload.recipe.model_dump()
        if recipe['id']!=original['id'] or recipe['version']!=original['version'] or payload.source_review.reviewer_id!=person.user_id:
            raise HTTPException(422,'현재 원본 버전과 본인 검토 기록을 사용해 주세요.')
        old={i['ingredient_id'] for i in original['ingredients']}
        new={i['ingredient_id'] for i in recipe['ingredients']}
        if payload.ingredient_id not in old: raise HTTPException(422,'원본의 변경할 재료를 선택해 주세요.')
        expected=old-{payload.ingredient_id}
        if payload.kind=='substitute':
            if not payload.replacement_ingredient_id or payload.replacement_ingredient_id==payload.ingredient_id:
                raise HTTPException(422,'다른 대체 재료를 지정해 주세요.')
            expected.add(payload.replacement_ingredient_id)
        elif payload.replacement_ingredient_id is not None: raise HTTPException(422,'생략에는 대체 재료를 지정하지 않습니다.')
        if new!=expected: raise HTTPException(422,'검토할 재료 변경의 범위가 다릅니다.')
        errors=review_errors(recipe,payload.source_review)
        if errors: raise HTTPException(422,' / '.join(errors[:5]))
        identity=json.dumps([original['id'],payload.kind,payload.ingredient_id,payload.replacement_ingredient_id],ensure_ascii=False)
        key='@change:'+hashlib.sha256(identity.encode()).hexdigest()
        packet=payload.model_dump(mode='json')
        packet['recipe']=recipe
        event=svc.registry.record(actor_id=person.user_id,request_id=payload.request_id,recipe_id=key,fingerprint=fingerprint(original),status='active',packet=packet)
        return {'event':event,'original_recipe_id':original['id'],'real_world_truth_proven':False}

    @app.post('/api/reviews')
    def register_review(payload:ReviewInput,person=Depends(actor),svc=Depends(connected)):
        if 'reviewer' not in person.roles: raise HTTPException(403,'검토 권한이 필요합니다.')
        supplied=payload.packet.recipe.model_dump()
        recipe=svc.repository.get_recipe(supplied['id'])
        review=payload.packet.source_review
        if fingerprint(supplied)!=fingerprint(recipe) or review is None or review.reviewer_id!=person.user_id:
            raise HTTPException(422,'현재 원본과 본인 검토 기록을 사용해 주세요.')
        errors=review_errors(recipe,review)
        if errors: raise HTTPException(422,' / '.join(errors[:5]))
        event=svc.registry.record(actor_id=person.user_id,request_id=payload.request_id,recipe_id=recipe['id'],fingerprint=fingerprint(recipe),status='active',packet=payload.packet.model_dump(mode='json'))
        return {'event':event,'real_world_truth_proven':False,'weights_applied':False}

    @app.post('/api/reviews/{recipe_id}/revoke')
    def revoke_review(recipe_id:str,payload:RevokeInput,person=Depends(actor),svc=Depends(connected)):
        if 'reviewer' not in person.roles: raise HTTPException(403,'검토 권한이 필요합니다.')
        old=svc.registry.latest(recipe_id)
        if not old: raise HTTPException(404,'검토 기록이 없습니다.')
        return svc.registry.record(actor_id=person.user_id,request_id=payload.request_id,recipe_id=recipe_id,fingerprint=old['fingerprint'],status='revoked',packet={'reason':payload.reason})

    return app
