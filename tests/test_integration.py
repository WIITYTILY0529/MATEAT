from copy import deepcopy
import json
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from integration_api import create_app
from integration_service import IntegrationService
from mateat.answer_guard import GroundedExplanation
from mateat.auth import AuthenticatedActor, AuthenticationRequired
from mateat.config import Settings
from mateat.models import Intent
from mateat.quality import expected_claims,fingerprint
from mateat.v3 import normalize_recipe


def recipes():
    raw=json.loads((Path(__file__).parents[1]/'supabase/recipe_v3_example.json').read_text(encoding='utf-8'))
    return [raw]


class Auth:
    def authenticate(self,token):
        if token not in {'alice','bob'}: raise AuthenticationRequired()
        return AuthenticatedActor(user_id=token,roles={'reviewer'} if token=='alice' else set())


class Model:
    mode='test_double'
    def interpret(self,message,context):
        if message=='다음': return Intent(action='next')
        if message=='추천': return Intent(action='search',include_missing=True)
        if '명란' in message: return Intent(action='select',recipe_id='R010')
        if message=='분량': return Intent(action='ask_recipe',question=message)
        if message=='대파 빼줘': return Intent(action='skip',ingredient_id='invalid')
        return Intent(action='clarify',clarification='요리 이름을 알려 주세요.')
    def answer(self,question,facts):
        item=next(i for i in facts['recipe']['ingredients'] if i['name']=='참기름')
        return GroundedExplanation(status='supported',text='참기름은 1큰술입니다.',citations=[{'fact_id':'ingredient:'+item['ingredient_id'],'quote':'참기름 1큰술'}])


@pytest.fixture
def setup(tmp_path):
    config=Settings(state_db=tmp_path/'state.db',review_registry_path=tmp_path/'reviews.db',trace_path=tmp_path/'trace.jsonl')
    svc=IntegrationService(config,loader=recipes,model=Model())
    client=TestClient(create_app(config,service=svc,authenticator=Auth()),raise_server_exceptions=False)
    client.headers.update({'Authorization':'Bearer alice','X-MATEAT-Request':'1'})
    return client,svc,config


def test_empty_data_volume_does_not_hide_packaged_policy(tmp_path,monkeypatch):
    import shutil
    import mateat.policy as policy
    package=tmp_path/'release'/'mateat'
    package.mkdir(parents=True)
    for name in ('policy.py','quality_policy.json'):
        shutil.copyfile(Path(policy.__file__).with_name(name),package/name)
    volume=package.parent/'data'
    volume.mkdir()  # A newly mounted data directory has no packaged policy file.
    monkeypatch.setattr(policy,'__file__',str(package/'policy.py'))
    config=Settings(state_db=volume/'state.db',review_registry_path=volume/'reviews.db')
    svc=IntegrationService(config,loader=recipes,model=Model())
    client=TestClient(create_app(config,service=svc,authenticator=Auth()))
    client.headers['Authorization']='Bearer alice'
    assert client.get('/api/session').status_code==200
    assert not (volume/'quality_policy.json').exists()


def state(client):
    r=client.get('/api/session')
    assert r.status_code==200,r.text
    return r.json()


def action(client,command,snapshot=None,request_id=None):
    s=(snapshot or state(client))['session']
    return client.post('/api/actions',json={'command':command,'request_id':request_id or str(uuid4()),'session_id':s['id'],'expected_version':s['version']})


def select(client):
    r=action(client,{'action':'select','recipe_id':'R010'})
    assert r.status_code==200,r.text
    assert r.json()['kind']=='recipe',r.text
    return r.json()


def finish(client):
    select(client)
    r=action(client,{'action':'start'})
    assert r.status_code==200,r.text
    assert r.json()['kind']=='cooking_step',r.text
    while state(client)['session']['current_step_index']<4:
        r=action(client,{'action':'next'})
        assert r.status_code==200,r.text
    r=action(client,{'action':'finish'})
    assert r.status_code==200,r.text
    return r


def test_health_and_auth(setup):
    client,_,_=setup
    assert client.get('/healthz').status_code==200
    client.headers.pop('Authorization')
    assert client.get('/api/session').status_code==401


def test_nulls_preserved_in_adapter(setup):
    client,_,_=setup
    view=client.get('/api/recipes')
    assert view.status_code==200,view.text
    recipe=view.json()['recipes'][0]
    assert recipe['servings']['min'] is None
    assert recipe['difficulty']['normalized'] is None
    assert recipe['_agent']['capabilities']['quantity_calculation'] is False
    assert recipe['_agent']['capabilities']['review_status']=='unreviewed'


def test_cooking_finish_replay_and_persistence(setup):
    client,svc,settings=setup
    finish(client)
    previous=state(client)
    assert len(previous['cooked'])==1
    r=action(client,{'action':'feedback','rating':4,'comment':'좋아요'})
    assert r.json()['kind']=='feedback_saved',r.text
    assert action(client,{'action':'save_recipe','comment':'다음에 다시'}).json()['kind']=='saved_recipe'
    restart=IntegrationService(settings,loader=recipes,model=Model())
    after=restart.snapshot('alice')
    assert after['session']['cooking_status']=='completed'
    assert len(after['cooked'])==1 and after['book'][0]['rating']==4


def test_early_finish_does_not_complete(setup):
    client,_,_=setup
    select(client);action(client,{'action':'start'})
    r=action(client,{'action':'finish'})
    assert r.json()['kind']=='validation_error',r.text
    assert state(client)['session']['cooking_status']=='cooking'
    assert not state(client)['cooked']


def test_buttons_and_chat_share_state(setup):
    client,_,_=setup
    select(client);action(client,{'action':'start'})
    s=state(client)['session']
    r=client.post('/api/chat',json={'question':'다음','request_id':'next-chat','session_id':s['id'],'expected_version':s['version']})
    assert r.status_code==200,r.text
    assert r.json()['session']['current_step_index']==1
    assert action(client,{'action':'previous'}).json()['session']['current_step_index']==0
    assert state(client)['searches'][0]['count']==1


def test_replay_does_not_repeat_step(setup):
    client,_,_=setup
    select(client);action(client,{'action':'start'})
    before=state(client)
    first=action(client,{'action':'next'},before,'same')
    second=action(client,{'action':'next'},before,'same')
    assert first.status_code==200 and second.status_code==200,second.text
    assert state(client)['session']['current_step_index']==1
    assert first.json()['session']['version']==second.json()['session']['version']


def test_version_conflict_no_partial_change(setup):
    client,_,_=setup
    select(client);before=state(client)
    action(client,{'action':'start'},before)
    r=action(client,{'action':'next'},before)
    assert r.status_code==409,r.text
    assert state(client)['session']['current_step_index']==0


def test_cross_account_session_denied(setup):
    client,_,_=setup
    alice=select(client)
    client.headers['Authorization']='Bearer bob'
    assert state(client)['book']==[]
    assert action(client,{'action':'start'},alice).status_code==404
    assert client.post('/api/sessions/'+alice['session']['id']+'/resume',json={}).status_code==404


def test_profile_conditions_apply_to_list_and_select(setup):
    client,_,_=setup
    w=state(client)['workspace'];w['state']['profile']['allergy']=['해산물']
    r=client.put('/api/workspace',json={'request_id':'allergy','expected_version':w['version'],'state':w['state']})
    assert r.status_code==200,r.text
    assert client.get('/api/recipes').json()['recipes']==[]
    assert action(client,{'action':'select','recipe_id':'R010'}).json()['kind']=='validation_error'


def test_prepare_and_unknown_quantity(setup):
    client,_,_=setup
    snapshot=select(client)
    key=snapshot['session']['selected_recipe']['_agent']['ingredients'][0]['ingredient_id']
    action(client,{'action':'start'})
    r=action(client,{'action':'prepare','prepare_ingredient_id':key,'checked':True})
    assert key in r.json()['session']['prepared_ingredient_ids']
    assert client.get('/api/quantities?servings=2').status_code==422


def test_csrf_and_invalid_contract(setup):
    client,_,_=setup
    client.headers['Origin']='https://elsewhere.example'
    assert action(client,{'action':'select','recipe_id':'R010'}).status_code==403
    client.headers.pop('Origin')
    assert client.post('/api/actions',json={'user_id':'bob'}).status_code==422


def test_no_arbitrary_static_file_access(setup):
    client,_,_=setup
    r=client.get('/app.js?filename=../../.env')
    assert r.status_code==200
    assert 'const LOGO' in r.text
    assert client.get('/.env').status_code==404


def test_workspace_import_requires_owner_and_is_once(setup):
    client,_,_=setup
    w=state(client)['workspace']
    body={'request_id':'import','expected_version':0,'confirmed_owner':False,'state':w['state'],'book':[],'cooked':[]}
    assert client.post('/api/import',json=body).status_code==422
    body['confirmed_owner']=True
    r=client.post('/api/import',json=body)
    assert r.status_code==200,r.text
    assert client.post('/api/import',json=body).status_code==200
    body['request_id']='other'
    assert client.post('/api/import',json=body).status_code==409


def test_reviews_require_reviewer(setup):
    client,svc,_=setup
    client.headers['Authorization']='Bearer bob'
    recipe=svc.repository.get_recipe('R010')
    r=client.post('/api/reviews',json={'request_id':'review','packet':{'recipe':recipe,'source_review':None}})
    assert r.status_code==403,r.text


def test_missing_persistent_volume_blocks_private_data(tmp_path):
    settings=Settings(state_db=tmp_path/'a.db',persistent_storage_path=tmp_path/'ordinary')
    app=create_app(settings,authenticator=Auth())
    client=TestClient(app)
    client.headers['Authorization']='Bearer alice'
    assert client.get('/healthz').status_code==200
    assert client.get('/api/session').status_code==503


def test_numeric_stock_consumed_once(setup):
    client,svc,_=setup
    recipe=svc.repository.get_recipe('R010')
    oil=next(i for i in recipe['ingredients'] if i['name']=='참기름')
    w=state(client)['workspace'];w['state']['fridge'][0]=['참기름']
    w['state']['stock']={oil['ingredient_id']:{'quantity':3,'unit':'T'}}
    assert client.put('/api/workspace',json={'request_id':'stock','expected_version':w['version'],'state':w['state']}).status_code==200
    finish(client)
    before=state(client)
    command={'action':'consume','consumption_ingredient_ids':[oil['ingredient_id']]}
    first=action(client,command,before,'consume')
    assert first.status_code==200 and first.json()['kind']=='inventory_consumed',first.text
    assert action(client,command,before,'consume').status_code==200
    assert state(client)['workspace']['state']['stock'][oil['ingredient_id']]['quantity']==2
    again=action(client,command)
    assert again.status_code==422,again.text
    assert state(client)['workspace']['state']['stock'][oil['ingredient_id']]['quantity']==2


def review_packet(recipe):
    facts=expected_claims(recipe)
    now=datetime.now(timezone.utc).isoformat()
    return {'recipe':recipe,'source_review':{'source_url':recipe['source']['url'],'publisher':'합성 검사 작성자','source_type':'primary',
            'retrieved_at':now,'reviewed_at':now,'reviewer_id':'alice','recipe_fingerprint':fingerprint(recipe),'commercial_status':'not_observed',
            'segments':[{'id':'test-only','kind':'recipe','text':'\n'.join(facts.values())}],
            'claims':[{'target':key,'status':'supported','segment_id':'test-only','quote':value} for key,value in facts.items()]}}


def test_reviewed_skip_confirm_and_revoke(setup):
    client,svc,_=setup
    original=svc.repository.get_recipe('R010')
    packet=review_packet(original)
    r=client.post('/api/reviews',json={'request_id':'source-review','packet':packet})
    assert r.status_code==200,r.text
    target=next(i for i in original['ingredients'] if i['name']=='쪽파')
    variant=deepcopy(original)
    variant['ingredients']=[i for i in variant['ingredients'] if i['ingredient_id']!=target['ingredient_id']]
    variant['steps'][0]['instruction']='합성 검사 전용: 준비한 밥과 오이를 그릇에 담는다.'
    review=review_packet(variant)['source_review']
    change={'request_id':'change-review','original_recipe_id':'R010','kind':'skip','ingredient_id':target['ingredient_id'],'recipe':variant,'source_review':review}
    r=client.post('/api/reviews/changes',json=change)
    assert r.status_code==200,r.text
    key=r.json()['event']['recipe_id']
    select(client)
    before=state(client)['session']['selected_recipe']
    assert action(client,{'action':'skip','ingredient_id':target['ingredient_id']}).json()['kind']=='confirmation'
    assert state(client)['session']['selected_recipe']['ingredients']==before['ingredients']
    r=action(client,{'action':'confirm'})
    assert r.status_code==200 and r.json()['kind']=='recipe_changed',r.text
    assert '쪽파' not in [i['name'] for i in r.json()['session']['selected_recipe']['ingredients']]
    assert '쪽파' in [i['name'] for i in svc.repository.get_recipe('R010')['ingredients']]
    assert client.post('/api/reviews/'+key+'/revoke',json={'request_id':'revoke','reason':'합성 검사 철회'}).status_code==200
    assert action(client,{'action':'start'}).json()['kind']=='validation_error'


def test_unreviewed_change_never_mutates(setup):
    client,svc,_=setup
    snapshot=select(client)
    key=svc.repository.get_recipe('R010')['ingredients'][0]['ingredient_id']
    r=action(client,{'action':'skip','ingredient_id':key})
    assert r.json()['kind']=='validation_error',r.text
    assert state(client)['session']['selected_recipe']==snapshot['session']['selected_recipe']


def test_grounded_answer_and_replayed_chat_history(setup):
    client,_,_=setup
    select(client)
    s=state(client)['session']
    body={'question':'분량','request_id':'oil-question','session_id':s['id'],'expected_version':s['version']}
    r=client.post('/api/chat',json=body)
    assert r.status_code==200,r.text
    assert r.json()['answer_validation']['status']=='passed_limited_checks',r.text
    assert '1큰술' in r.json()['answer']
    assert client.post('/api/chat',json=body).status_code==200
    assert state(client)['searches'][0]['count']==1


def test_same_initial_session_and_reset_replay(setup):
    client,_,_=setup
    a=state(client)['session']['id'];b=state(client)['session']['id']
    assert a==b
    r=client.post('/api/reset',json={'request_id':'reset-once'})
    key=r.json()['session']['id']
    assert key!=a
    assert client.post('/api/reset',json={'request_id':'reset-once'}).json()['session']['id']==key


def test_imported_search_has_no_invented_times(setup):
    client,_,_=setup
    w=state(client)['workspace']
    r=client.post('/api/import',json={'request_id':'legacy-query','expected_version':0,'confirmed_owner':True,'state':w['state'],'searches':['예전 검색']})
    assert r.status_code==200,r.text
    search=r.json()['searches'][0]
    assert search['count']==0 and search['d'] is None and search['first_at'] is None


def test_workspace_aliases_cannot_be_forged(setup):
    client,_,_=setup
    w=state(client)['workspace']
    w['state']['aliases']={'custom':'anything'}
    r=client.put('/api/workspace',json={'request_id':'forged-mapping','expected_version':0,'state':w['state']})
    assert r.status_code==422


def test_candidate_token_and_replay(setup):
    client,svc,_=setup
    def two():
        a=recipes()[0];b=deepcopy(a);b['recipe_id']='R011'
        return [a,b]
    svc.repository.loader=two
    svc.repository.refresh(force=True)
    result=action(client,{'action':'search','include_missing':True})
    assert result.status_code==200,result.text
    r=result.json();s=r['session']
    assert len(r['recipes'])==2 and r['choice_token']
    body={'choice_token':r['choice_token'],'candidate':2,'request_id':'candidate-two','session_id':s['id'],'expected_version':s['version']}
    selected=client.post('/api/select',json=body)
    assert selected.status_code==200,selected.text
    assert selected.json()['session']['selected_recipe']['recipe_id']=='R011'
    assert client.post('/api/select',json=body).status_code==200
    body.update(request_id='expired-token',expected_version=state(client)['session']['version'])
    assert client.post('/api/select',json=body).status_code==409


def test_listing_does_not_modify_active_session(setup):
    client,_,_=setup
    action(client,{'action':'search','include_missing':True})
    before=state(client)['session']
    assert client.get('/api/recipes').status_code==200
    assert state(client)['session']==before


def test_unsupported_answer_number_guarded(setup):
    client,svc,_=setup
    select(client)
    def bad(question,data):
        item=next(i for i in data['recipe']['ingredients'] if i['name']=='참기름')
        return GroundedExplanation(status='supported',text='999큰술을 넣으세요.',citations=[{'fact_id':'ingredient:'+item['ingredient_id'],'quote':'참기름 1큰술'}])
    svc.agent.model.answer=bad
    s=state(client)['session']
    r=client.post('/api/chat',json={'question':'분량','request_id':'bad-number','session_id':s['id'],'expected_version':s['version']})
    assert r.status_code==200,r.text
    assert r.json()['kind']=='answer_guarded'
    assert '999' not in r.json()['answer']


def test_model_failure_does_not_commit(setup):
    client,svc,_=setup
    from mateat.models import ModelUnavailable
    before=state(client)['session']
    def failed(message,context): raise ModelUnavailable('모델 연결을 확인해 주세요.')
    svc.agent.model.interpret=failed
    r=client.post('/api/chat',json={'question':'질문','request_id':'model-failure','session_id':before['id'],'expected_version':before['version']})
    assert r.status_code==503
    assert state(client)['session']==before


def test_mapping_merges_only_compatible_units(setup):
    client,svc,_=setup
    from mateat.workspace import ingredient_id
    oil=next(i for i in svc.repository.get_recipe('R010')['ingredients'] if i['name']=='참기름')
    custom=ingredient_id('직접 입력 오일')
    w=state(client)['workspace'];w['state']['fridge'][0]=['직접 입력 오일','참기름']
    w['state']['stock']={custom:{'quantity':1,'unit':'T'},oil['ingredient_id']:{'quantity':2,'unit':'T'}}
    r=client.put('/api/workspace',json={'request_id':'mapping-seed','expected_version':0,'state':w['state']})
    assert r.status_code==200,r.text
    body={'request_id':'mapping','expected_version':1,'name':'직접 입력 오일','target_id':oil['ingredient_id'],'confirmed':False}
    assert client.post('/api/map-ingredient',json=body).status_code==422
    body['confirmed']=True
    r=client.post('/api/map-ingredient',json=body)
    assert r.status_code==200,r.text
    assert r.json()['workspace']['state']['stock'][oil['ingredient_id']]['quantity']==3
    assert r.json()['ingredient_keys']['직접 입력 오일']==oil['ingredient_id']


def test_school_only_provider_configuration(monkeypatch):
    from integration_service import runtime_settings
    for name in ('MINIAPP_APP_ID','MINIAPP_LLM_BASE_URL','MINIAPP_LLM_API_KEY'):
        monkeypatch.delenv(name,raising=False)
    monkeypatch.setenv('ANSWER_API_BASE_URL','https://unapproved-provider.invalid/v1')
    monkeypatch.setenv('ANSWER_API_KEY','synthetic-test-value')
    monkeypatch.setenv('ANSWER_API_MODEL','synthetic-model')
    settings=runtime_settings()
    assert not settings.llm_ready


def test_mass_conversion_and_unknown_servings():
    from mateat.quantities import plan_quantities
    from mateat.workspace import ingredient_id
    raw=recipes()[0]
    raw['servings']={'min':2,'max':2,'explicit':True}
    raw['ingredients']=[{'name':'쌀','normalized_name':'쌀','amount_raw':'100g','amount_value':100,'unit':'g','optional':False}]
    recipe=normalize_recipe(raw)
    result=plan_quantities(recipe,[{'ingredient_id':ingredient_id('쌀'),'quantity':0.3,'unit':'kg'}],servings=4)
    assert result['items'][0]['required_quantity']=='200'
    assert result['items'][0]['status']=='sufficient'
