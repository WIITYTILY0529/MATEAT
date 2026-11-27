"""Composition of reused agent modules and the new app's compatibility API."""
from copy import deepcopy
from pathlib import Path
import os
from urllib.parse import urlsplit

from mateat.agent import MateatAgent
from mateat.config import Settings
from mateat.lifecycle import ReviewRegistry
from mateat.llm import MiWorkModel
from mateat.models import DomainError
from mateat.quality import SourceGate
from mateat.store import StateStore
from mateat.telemetry import TraceSink
from mateat.v3 import SupabaseRepository, to_v3
from mateat.v3_tools import V3Executor
from mateat.workspace import WorkspaceStore,ingredient_id


def runtime_settings():
    cloud=bool(os.getenv('MINIAPP_APP_ID'))
    root=Path(os.getenv('MATEAT_DATA_DIR') or ('/app/data' if cloud else str(Path(__file__).parent/'runtime')))
    base=Settings.from_env()
    updates={'model':base.model or 'gpt-5.6-luna','state_db':root/'mateat.sqlite3','review_registry_path':root/'reviews.sqlite3',
             'trace_path':root/'requests.jsonl','persistent_storage_path':root if cloud else None,
             'auth_mode':'miwork_jwt' if cloud else base.auth_mode,
             'public_origin':base.public_origin or ('https://mateat-chatbot.ai.hy.miwork.ai' if cloud else None)}
    # Existing school-compatible app credentials may be kept; never route to a
    # personal provider merely because the transport speaks the same protocol.
    legacy=os.getenv('ANSWER_API_BASE_URL','').strip()
    try:
        url=urlsplit(legacy)
        school=url.scheme=='https' and (url.hostname=='miwork.ai' or (url.hostname or '').endswith('.miwork.ai'))
    except ValueError:
        school=False
    if not base.llm_ready and school:
        updates.update(base_url=legacy,api_key=os.getenv('ANSWER_API_KEY') or None,model=os.getenv('ANSWER_API_MODEL') or base.model)
    return Settings.model_validate({**base.model_dump(),**updates})


class IntegrationService:
    def __init__(self,settings,*,loader=None,model=None):
        self.settings=settings
        self.store=StateStore(settings.state_db)
        self.workspace=WorkspaceStore(self.store)
        self.repository=SupabaseRepository(self.workspace,loader)
        self.registry=ReviewRegistry(settings.review_registry_path or settings.state_db.with_name('reviews.sqlite3'))
        self.repository.registry=self.registry
        gate=SourceGate(registry=self.registry)
        selected_model=model if model is not None else MiWorkModel(settings) if settings.llm_ready else None
        self.agent=MateatAgent(self.repository,self.store,selected_model,trace_sink=TraceSink(settings.trace_path),
                              ranking_mode='baseline',allow_development_recipes=False,model_name=settings.model,source_gate=gate)
        self.agent.tools=V3Executor(self.repository,source_gate=gate,allow_development_recipes=False)

    def active(self,user_id):
        key=self.workspace.active(user_id)
        if key is None:
            return self.workspace.create_session(user_id)
        return self.store.get_session(key,user_id)

    @staticmethod
    def workspace_packet(workspace):
        state=workspace['state']
        keys={name:state['aliases'].get(ingredient_id(name),ingredient_id(name)) for shelf in state['fridge'] for name in shelf}
        return {'workspace':workspace,'ingredient_keys':keys}

    def session_view(self,session):
        result=session.model_dump(mode='json')
        result['selected_recipe']=to_v3(session.selected_recipe) if session.selected_recipe else None
        if result['pending']:
            result['pending'].pop('proposed_recipe',None)
        return result

    def snapshot(self,user_id):
        workspace=self.workspace.read(user_id)
        session=self.active(user_id)
        feedback={r['recipe_id']:r for r in reversed(self.store.list_feedback(user_id))}
        with self.store._connection() as db:
            hidden={r['recipe_id'] for r in db.execute('SELECT recipe_id FROM hidden_books WHERE user_id=?',(user_id,))}
        book=[];seen=set()
        for record in self.store.list_saved(user_id):
            recipe=record['recipe'];key=recipe['id']
            if key in seen or key in hidden: continue
            seen.add(key)
            book.append({'recipe':to_v3(recipe),'date':record['updated_at'],'rating':feedback.get(key,{}).get('rating',0),
                         'note':record.get('note') or '', 'fresh':False})
        cooked=[]
        for run in self.store.list_cooking_runs(user_id,limit=50)['items']:
            data=run.get('feedback') or {}
            cooked.append({'recipe_name':run['title'],'run_id':run['run_id'],'date':run['completed_at'],
                           'rating':data.get('rating',0),'note':data.get('comment',''),'provenance':run['provenance']})
        legacy=self.workspace.legacy(user_id) or {}
        for old in legacy.get('book',[]):
            if old['recipe_id'] in seen or old['recipe_id'] in hidden: continue
            try: recipe=self.repository.get_recipe(old['recipe_id'])
            except DomainError: continue
            book.append({'recipe':to_v3(recipe),'date':old.get('date'),'rating':old.get('rating',0),'note':old.get('note',''),
                         'legacy':True,'fresh':False})
        cooked.extend(legacy.get('cooked',[]))
        return {**self.workspace_packet(workspace),'session':self.session_view(session),'book':book,'cooked':cooked,
                'searches':self.workspace.searches(user_id),'import_available':self.workspace.legacy(user_id) is None and workspace['version']==0}

    def packet(self,user_id,response):
        session=self.store.get_session(response.session_id,user_id)
        self.workspace.activate(user_id,session.id)
        entries=[]
        if response.kind=='recommendations':
            for index,row in enumerate(response.data.get('recipes',[]),1):
                recipe=self.repository.get_recipe_view(row['recipe_id'],user_id=user_id,use_fridge=session.use_fridge)
                entries.append({'candidate':index,'data':to_v3(recipe)})
        elif response.data.get('recipe') or session.selected_recipe:
            entries=[{'candidate':1,'data':to_v3(response.data.get('recipe') or session.selected_recipe)}]
        result={'answer':response.message,'answer_format':'choices' if response.kind=='recommendations' and entries else 'steps' if response.kind=='recipe' else 'text',
                'recipes':entries,'choice_token':session.choice_token,'pending':session.pending.model_dump(exclude={'proposed_recipe'}) if session.pending else None,
                'kind':response.kind,'answer_validation':response.data.get('answer_validation'),**self.snapshot(user_id)}
        if response.kind=='ingredient_options': result['ingredient_options']=response.data
        if response.kind=='shopping_link': result['shopping_url']=response.data['url']
        if response.kind=='recommendations': result['filter_log']=response.data.get('blocked',[])
        return result
