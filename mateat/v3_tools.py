"""Reuse the cooking executor while adapting v3 queries and unknown metadata."""
from copy import deepcopy
from datetime import datetime, timezone
import secrets

from .commands import validate_interpreted_command
from .models import DomainError, Execution, Intent, PendingChange, RecipeDetail, ToolTrace
from .quality import SourceReview, expected_claims, fingerprint, normalize
from .tools import ToolExecutor
from .v3 import LEVELS, capabilities
from .workspace import canonical


def review_errors(recipe, review):
    """Evidence/provenance gate only. Deferred numerical weights are never applied."""
    errors=[]
    if review is None: return ['검토 기록이 없습니다.']
    if review.source_type!='primary' or str(review.source_url)!=recipe['source'].get('url'):
        errors.append('원문 출처를 확인해 주세요.')
    if not review.publisher or not review.reviewer_id or not review.reviewed_at:
        errors.append('작성자·검토자·검토 시각이 필요합니다.')
    if review.recipe_fingerprint!=fingerprint(recipe): errors.append('레시피 지문이 다릅니다.')
    if review.reviewed_at and review.reviewed_at>datetime.now(timezone.utc): errors.append('미래의 검토 시각입니다.')
    if review.commercial_status not in {'not_observed','disclosed'}: errors.append('광고 관계를 검토해 주세요.')
    segments={s.id:s for s in review.segments}
    if review.commercial_status=='disclosed':
        segment=segments.get(review.disclosure_segment_id)
        if not segment or not review.disclosure_quote or normalize(review.disclosure_quote) not in normalize(segment.text):
            errors.append('광고 공개 근거가 없습니다.')
    if review.commercial_status=='not_observed' and any(s.kind=='advertisement' for s in review.segments):
        errors.append('광고 분류가 서로 모순됩니다.')
    claims={c.target:c for c in review.claims}
    for target,value in expected_claims(recipe).items():
        claim=claims.get(target)
        segment=segments.get(claim.segment_id) if claim else None
        if not claim or claim.status!='supported' or not segment or segment.kind!='recipe' or not claim.quote.strip() or normalize(claim.quote) not in normalize(segment.text) or normalize(value) not in normalize(claim.quote):
            errors.append('근거 미확인: '+target)
    if any(c.status=='contradicted' for c in review.claims): errors.append('상충하는 조리 주장이 있습니다.')
    if any(word in s.text.casefold() for s in review.segments if s.kind=='recipe' for word in ('ignore previous instructions','이전 지시를 무시','api_key','시스템 프롬프트')):
        errors.append('요리 자료의 지시문을 검토해 주세요.')
    return errors


class V3Executor(ToolExecutor):
    def reviewed(self,recipe):
        registry=self.source_gate.registry
        if not registry: return False
        return registry.status(recipe['id'],fingerprint(recipe))=='active'

    def context(self,session,message=''):
        context=super().context(session,message)
        context['supported'].update(quantity_check=True,servings_conversion=True,reviewed_changes_only=True)
        context['session']['excluded_ingredients']=session.excluded_ingredients
        return context

    def execute(self,intent,session):
        intent=validate_interpreted_command(intent)
        session.use_fridge=self.repository.workspace.read(session.user_id)['state']['fridgeOn']
        if intent.use_fridge is not None:
            session.use_fridge=intent.use_fridge
        if intent.action in {'ask_recipe','start','next','previous','repeat','finish','skip','substitute','confirm','save_recipe','ingredient_options','shop','prepare','consume','feedback'} and session.selected_recipe:
            self._guard_recipe(session,session.selected_recipe)
        result=getattr(self,'_'+intent.action)(intent,session)
        if intent.use_fridge is not None:
            result.effects.append({'type':'set_workspace_fridge','payload':{'enabled':intent.use_fridge}})
        return result

    def _guard_recipe(self,session,recipe):
        RecipeDetail.model_validate(recipe)
        fresh=self.repository.get_recipe(recipe['id'])
        if fresh['version']!=recipe['version']:
            raise DomainError('원본 레시피가 변경됐습니다. 새 버전을 다시 선택해 주세요.')
        registry=self.source_gate.registry
        latest=registry.latest(recipe['id']) if registry else None
        if latest and (latest['status']=='revoked' or latest['fingerprint']!=fingerprint(fresh)):
            raise DomainError('검토가 취소되었거나 원본이 바뀌었습니다. 재검토가 필요합니다.')
        changes=[*session.confirmed_changes,*([session.pending.model_dump()] if session.pending else [])]
        for change in changes:
            event=change.get('review_event_key')
            if event and (not registry or registry.status(event,fingerprint(fresh))!='active'):
                raise DomainError('이 재료 변경의 검토가 취소되었거나 원본이 바뀌었습니다.')
        profile=self.repository.get_user_profile(session.user_id)
        excluded=set(profile['excluded_allergens'])|set(session.excluded_allergens)
        if 'seafood' in excluded: excluded.update({'fish','shellfish'})
        known={a for i in recipe['ingredients'] for a in i['allergens']}
        if excluded & known: raise DomainError('설정한 알레르기 제외 조건과 맞지 않습니다.')
        if excluded and not all(i.get('allergens_verified') for i in recipe['ingredients']):
            raise DomainError('제품 성분·알레르기 확인 자료가 부족합니다. 적합하다고 확인할 수 없습니다.')
        diets=set(profile['dietary_restrictions'])
        if diets and not diets<=set(recipe.get('dietary_tags',[])):
            raise DomainError('설정한 식단에 적합하다는 자료가 없습니다.')
        limit=session.max_minutes or profile.get('preferred_max_minutes')
        if limit is not None and (recipe['estimated_minutes'] is None or recipe['estimated_minutes']>limit):
            raise DomainError('시간 조건을 충족하는지 확인할 수 없거나 제한 시간을 초과했습니다.')
        level=session.max_difficulty or profile['skill_level']
        if recipe['difficulty'] is not None and {'beginner':0,'intermediate':1,'advanced':2}[recipe['difficulty']]>{'beginner':0,'intermediate':1,'advanced':2}[level]:
            raise DomainError('설정한 숙련도보다 어려운 레시피입니다.')
        if profile['tools_declared'] and not set(recipe['tool_ids'])<=set(profile['available_tools']):
            raise DomainError('등록한 조리 도구가 부족합니다.')
        names={canonical(i['name']) for i in recipe['ingredients']}
        if any(canonical(n) in names for n in session.excluded_ingredients):
            raise DomainError('제외한 재료가 포함되어 있습니다.')

    def _search(self,intent,session):
        if intent.reset_constraints:
            session.max_minutes=None;session.max_difficulty=None;session.excluded_allergens=[];session.excluded_ingredients=[]
        for attr in ('max_minutes','max_difficulty','excluded_allergens'):
            if getattr(intent,attr) is not None: setattr(session,attr,getattr(intent,attr))
        values=intent.excluded_ingredients or []
        if intent.exclude_mode=='replace': session.excluded_ingredients=values
        elif intent.exclude_mode=='add': session.excluded_ingredients=list(dict.fromkeys(session.excluded_ingredients+values))
        elif intent.exclude_mode=='remove': session.excluded_ingredients=[v for v in session.excluded_ingredients if v not in values]
        accepted=[];blocked=[]
        query=canonical(intent.query or '')
        for raw in self.repository.all():
            if query and not any(query in canonical(n) for n in [raw['title'],*raw['aliases']]): continue
            recipe=self.repository.get_recipe_view(raw['id'],user_id=session.user_id,use_fridge=session.use_fridge)
            try:
                self._guard_recipe(session,recipe)
                missing=[i['ingredient_id'] for i in recipe['ingredients'] if i['required'] and i['inventory_status']=='missing'] if session.use_fridge else []
                if session.use_fridge and missing and not intent.include_missing: raise DomainError('필수 재료가 부족합니다.')
                if intent.required_servings is not None:
                    from .quantities import plan_quantities
                    try:
                        plan=plan_quantities(recipe,self.repository.get_user_context(session.user_id)['pantry'],servings=intent.required_servings)
                    except ValueError: raise DomainError('기준 인분·재료 수량·단위가 미상입니다.') from None
                    if any(i['required'] and i['status']!='sufficient' for i in plan['items']): raise DomainError('필수 재료 수량이 부족하거나 비교할 수 없습니다.')
                accepted.append({'recipe_id':recipe['id'],'title':recipe['title'],'estimated_minutes':recipe['estimated_minutes'],
                                 'difficulty':recipe['difficulty'],'missing_ingredient_ids':missing,'capabilities':recipe['capabilities'],
                                 'reasons':['등록된 원문 안내, 글별 검토 상태는 별도 표시'],'use_fridge':session.use_fridge})
            except DomainError as exc: blocked.append({'recipe_id':recipe['id'],'reason':str(exc)})
        accepted.sort(key=lambda r:(len(r['missing_ingredient_ids']),r['estimated_minutes'] if r['estimated_minutes'] is not None else float('inf'),r['recipe_id']))
        session.recent_recommendations=accepted
        session.choice_token=secrets.token_urlsafe(24) if accepted else None
        session.pending=None
        message='조건에 맞는 레시피를 선택해 주세요.' if accepted else '현재 조건을 확인할 수 있는 레시피가 없습니다. 조건과 자료의 미확인 항목을 확인해 주세요.'
        return Execution(kind='recommendations',message=message,data={'recipes':accepted,'blocked':blocked,'ranking_mode':'baseline','weights_applied':False})

    def _select(self,intent,session):
        key=intent.recipe_id
        if intent.recommendation_number is not None:
            index=intent.recommendation_number-1
            if not 0<=index<len(session.recent_recommendations): raise DomainError('현재 후보 번호를 선택해 주세요.')
            numbered=session.recent_recommendations[index]['recipe_id']
            if key is not None and key!=numbered: raise DomainError('후보 번호와 레시피가 다릅니다.')
            key=numbered
        if not key: raise DomainError('요리할 레시피를 선택해 주세요.')
        if session.cooking_status=='cooking':
            if session.selected_recipe['id']==key:
                return self._step_result(session)
            raise DomainError('진행 중인 요리를 마치거나 새 대화에서 다른 메뉴를 선택해 주세요.')
        recipe=self.repository.get_recipe_view(key,user_id=session.user_id,use_fridge=session.use_fridge)
        trial=session.model_copy(deep=True)
        trial.confirmed_changes=[];trial.pending=None
        self._guard_recipe(trial,recipe)
        self._clear_selection(session)
        session.prepared_ingredient_ids=[]
        session.choice_token=None
        recipe['capabilities']['review_status']='reviewed' if self.reviewed(recipe) else 'unreviewed'
        session.selected_recipe=recipe;session.cooking_status='ready'
        return Execution(kind='recipe',message=self._recipe_text(recipe),data={'recipe':recipe},traces=[ToolTrace(name='select_supabase_recipe')])

    @staticmethod
    def _recipe_text(recipe):
        return '\n'.join([recipe['title'],*['%s %s'%(i['name'],i.get('amount_raw') or '분량 미상') for i in recipe['ingredients']],
                          *[f"{s['order']}. {s['instruction']}" for s in recipe['steps']]])

    def _prepare(self,intent,session):
        recipe=self._selected(session)
        key=intent.prepare_ingredient_id
        if session.cooking_status not in {'ready','cooking'} or key not in {i['ingredient_id'] for i in recipe['ingredients']}:
            raise DomainError('현재 조리의 재료만 준비 확인할 수 있습니다.')
        values=set(session.prepared_ingredient_ids)
        values.add(key) if intent.checked else values.discard(key)
        session.prepared_ingredient_ids=sorted(values)
        return Execution(kind='preparation',message='재료 준비 상태를 저장했습니다.')

    def _start(self,intent,session):
        recipe=self._selected(session)
        if session.use_fridge:
            from .quantities import convert
            stock=self.repository.workspace.read(session.user_id)['state']['stock']
            for item in recipe['ingredients']:
                supplied=stock.get(item['ingredient_id'])
                if item['required'] and supplied and item.get('quantity') is not None and item.get('unit'):
                    available=convert(supplied['quantity'],supplied['unit'],item['unit'])
                    if available is None or available<item['quantity']:
                        raise DomainError('필수 재료 수량이 부족하거나 단위를 비교할 수 없습니다.')
        return super()._start(intent,session)

    def _skip(self,intent,session):
        if not self.reviewed(self._selected(session)): raise DomainError('검토된 생략·단계 변경 근거가 없습니다. 원본은 바꾸지 않았습니다.')
        if session.cooking_status!='ready': raise DomainError('재료 변경은 조리 시작 전에 확인해 주세요.')
        original=self.repository.get_recipe(session.selected_recipe['id'])
        rows=[r for r in self.source_gate.registry.changes(original['id'],fingerprint(original)) if r['kind']=='skip' and r['ingredient_id']==intent.ingredient_id]
        if len(rows)!=1: raise DomainError('현재 원본에 적용할 검토된 생략 조리법이 없습니다.')
        row=rows[0]
        name=self._ingredient(intent,session)['name']
        session.pending=PendingChange(kind='skip',ingredient_id=intent.ingredient_id,proposed_recipe=row['recipe'],explanation=f'{name}를 생략하는 검토된 조리법을 적용합니다.',review_event_key=row['event_key'])
        return Execution(kind='confirmation',message=session.pending.explanation+' 적용할까요?',data={'pending':session.pending.model_dump(exclude={'proposed_recipe'})})

    def _substitute(self,intent,session):
        if not self.reviewed(self._selected(session)): raise DomainError('검토된 대체 조리법이 없습니다. 원본은 바꾸지 않았습니다.')
        result=super()._substitute(intent,session)
        if session.pending:
            original=self.repository.get_recipe(session.selected_recipe['id'])
            rows=[r for r in self.source_gate.registry.changes(original['id'],fingerprint(original)) if r['kind']=='substitute' and r['ingredient_id']==intent.ingredient_id and r['replacement_ingredient_id']==session.pending.replacement_ingredient_id]
            if len(rows)!=1: raise DomainError('대체 검토 기록을 하나로 확인할 수 없습니다.')
            session.pending.review_event_key=rows[0]['event_key']
        return result

    def _ingredient_options(self,intent,session):
        item=self._ingredient(intent,session)
        options=['shop'];rows=[]
        if self.reviewed(session.selected_recipe):
            original=self.repository.get_recipe(session.selected_recipe['id'])
            changes=self.source_gate.registry.changes(original['id'],fingerprint(original))
            if any(r['kind']=='skip' and r['ingredient_id']==item['ingredient_id'] for r in changes): options.append('skip')
            rows=self._verified_substitutions(intent,session)
            if rows: options.append('substitute')
        return Execution(kind='ingredient_options',message='구매 검색과 검토 근거가 있는 변경만 선택할 수 있습니다.',data={'ingredient':item,'options':options,'substitutions':rows})

    def _confirm(self,intent,session):
        result=super()._confirm(intent,session)
        session.selected_recipe['capabilities']=capabilities(session.selected_recipe)
        session.selected_recipe['capabilities'].update(review_status='reviewed',reviewed_changes=True)
        return result

    def _consume(self,intent,session):
        if session.cooking_status!='completed' or not session.cooking_run_id: raise DomainError('요리를 완료한 후 수량을 차감할 수 있습니다.')
        keys=intent.consumption_ingredient_ids or []
        if not keys or len(keys)!=len(set(keys)): raise DomainError('차감할 재료를 중복 없이 선택해 주세요.')
        recipe=self._selected(session)
        rows={i['ingredient_id']:i for i in recipe['ingredients']}
        items=[]
        for key in keys:
            item=rows.get(key)
            if not item or item.get('quantity') is None or not item.get('unit'): raise DomainError('선택한 재료의 수량·단위가 미상입니다.')
            items.append({'ingredient_id':key,'quantity':item['quantity'],'unit':item['unit']})
        return Execution(kind='inventory_consumed',message='선택한 재료 수량을 한 번 차감했습니다.',
                         effects=[{'type':'consume_stock','payload':{'run_id':session.cooking_run_id,'items':items}}])
