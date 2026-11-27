"""Read-only Supabase adapter. Missing evidence stays missing."""
from copy import deepcopy
import hashlib
import json
from math import isfinite
from threading import RLock
from time import monotonic

from .models import DomainError, RecipeDetail
from .quality import fingerprint
from .workspace import canonical, ingredient_id

ALLERGENS={'egg','fish','shellfish','soy','wheat','milk','sesame','nuts'}
ALLERGY_LABELS={'견과류':'nuts','유제품':'milk','계란':'egg','해산물':'seafood','글루텐':'wheat'}
DIETS={'채식':'vegetarian','비건':'vegan','페스코':'pescatarian','저탄수':'low_carb'}
LEVELS={'초보':'beginner','중급':'intermediate','고급':'advanced','하':'beginner','중':'intermediate','상':'advanced',
        '쉬움':'beginner','보통':'intermediate','어려움':'advanced','easy':'beginner','medium':'intermediate','hard':'advanced',
        'beginner':'beginner','intermediate':'intermediate','advanced':'advanced'}


def positive(value):
    if type(value) not in {int,float} or not isfinite(value) or value<=0:
        return None
    return value


def tool_id(name):
    return 'tool:'+hashlib.sha256(canonical(name).encode()).hexdigest()[:16]


def normalize_recipe(raw):
    raw=deepcopy(raw)
    identifier=raw['recipe_id']
    if not isinstance(identifier,str) or not identifier or len(identifier)>200 or identifier.startswith('@change:'):
        raise ValueError('Invalid recipe ID')
    content={k:v for k,v in raw.items() if k not in {'source_review','reviewed_changes'}}
    digest=hashlib.sha256(json.dumps(content,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()).hexdigest()
    ingredients={}
    for item in raw.get('ingredients',[]):
        name=item.get('normalized_name') or item.get('name')
        if not isinstance(name,str) or not name.strip():
            raise ValueError('Empty ingredient')
        key=ingredient_id(name)
        amount=positive(item.get('amount_value'))
        unit=item.get('unit') if isinstance(item.get('unit'),str) and item['unit'].strip() else None
        row={'ingredient_id':key,'name':name,'quantity':amount,'unit':unit,'amount_raw':item.get('amount_raw') or '',
             'required':not bool(item.get('optional',False)),'allergens':item.get('allergens',[]),
             'allergens_verified':item.get('allergens_verified') is True,'can_skip':False,'inventory_status':'not_checked','actions':[]}
        if not isinstance(row['allergens'],list) or not all(x in ALLERGENS for x in row['allergens']):
            raise ValueError('Invalid allergen labels')
        if key in ingredients:
            old=ingredients[key]
            old['quantity']=old['quantity']+amount if old['quantity'] is not None and amount is not None and unit==old['unit'] else None
            old['amount_raw']=' + '.join(filter(None,[old['amount_raw'],row['amount_raw']]))
            old['required']=old['required'] or row['required']
            old['allergens']=sorted(set(old['allergens']+row['allergens']))
            old['allergens_verified']=old['allergens_verified'] and row['allergens_verified']
        else:
            ingredients[key]=row
    steps=[{'id':f'{identifier}:step:{s["order"]}','order':s['order'],'instruction':s['text']}
           for s in sorted(raw.get('steps',[]),key=lambda s:s['order'])]
    tools=[{'id':tool_id(t['name']),'name':t['name'],'required':t.get('required') is True,'spec':t.get('spec')}
           for t in raw.get('cooking_tools',[]) if isinstance(t.get('name'),str) and t['name'].strip()]
    servings=raw.get('servings') or {}
    count=positive(servings.get('min'))
    count=int(count) if count is not None and count==int(count) and servings.get('max') in {None,count} else None
    source=raw.get('source') or {}
    result={'id':identifier,'title':raw['recipe_name'],'version':int(digest[:8],16)+1,'version_basis':'content_sha256',
            'servings':count,'estimated_minutes':positive((raw.get('time') or {}).get('total_minutes')),
            'difficulty':LEVELS.get((raw.get('difficulty') or {}).get('normalized')),
            'ingredients':list(ingredients.values()),'steps':steps,'cooking_tools':tools,
            'tool_ids':[t['id'] for t in tools if t['required']],
            'source':{'kind':'unverified_external','url':source.get('url'),'display_label':source.get('post_author') or '네이버 블로그'},
            'tags':raw.get('tags',[]),'dietary_tags':raw.get('dietary_tags',[]),'data_type':'unverified_external',
            'aliases':raw.get('aliases',[]),'_raw':raw,'content_sha256':digest}
    result=RecipeDetail.model_validate(result).model_dump(mode='json')
    result['capabilities']=capabilities(result)
    return result


def capabilities(recipe):
    quantity=all(i.get('quantity') is not None and i.get('unit') for i in recipe['ingredients'])
    reasons=[]
    if not quantity: reasons.append('일부 재료 수량 또는 단위가 미상입니다.')
    if recipe.get('servings') is None: reasons.append('기준 인분이 미상입니다.')
    if recipe.get('difficulty') is None: reasons.append('난이도가 미상입니다.')
    return {'read':True,'cook':bool(recipe.get('steps')),'quantity_calculation':bool(quantity and recipe.get('servings')),
            'quantity_consumption':bool(quantity),'nutrition':False,'reviewed_changes':False,
            'review_status':'unreviewed','limitations':reasons+['등록 자료이며 게시글별 검토 승인은 별도입니다.']}


def to_v3(recipe):
    raw=recipe.get('_raw',{})
    allowed={'post_id','recipe_id','recipe_name','aliases','recipe_summary','ingredients','servings','time','difficulty',
             'cooking_tools','cuisine','category','steps','source','substitutions','tips'}
    result={k:deepcopy(v) for k,v in raw.items() if k in allowed}
    result.update(recipe_id=recipe['id'],recipe_name=recipe['title'])
    result['time']={**(result.get('time') or {}),'total_minutes':recipe.get('estimated_minutes')}
    result['servings']={**(result.get('servings') or {}),'min':recipe.get('servings'),'max':recipe.get('servings')}
    result['difficulty']={**(result.get('difficulty') or {}),'normalized':recipe.get('difficulty')}
    # Render confirmed session changes rather than silently showing the original.
    result['ingredients']=[{'name':i['name'],'normalized_name':i['name'],'amount_raw':i.get('amount_raw') or '',
                            'amount_value':i.get('quantity'),'unit':i.get('unit'),'optional':not i['required'],
                            'ingredient_id':i['ingredient_id']} for i in recipe['ingredients']]
    result['steps']=[{'order':s['order'],'text':s['instruction'],'id':s['id']} for s in recipe['steps']]
    result['_agent']={'version':recipe['version'],'capabilities':recipe.get('capabilities',capabilities(recipe)),
                      'ingredients':[{k:i.get(k) for k in ('ingredient_id','name','quantity','unit','inventory_status','actions')} for i in recipe['ingredients']]}
    return result


class SupabaseRepository:
    data_origin='supabase_v3'
    user_data_kind='account_owned_workspace'

    def __init__(self,workspace,loader=None):
        if loader is None:
            from recipe_store import list_recipes
            loader=list_recipes
        self.workspace,self.loader=workspace,loader
        self._recipes={}
        self._loaded=-1000
        self._lock=RLock()
        self.invalid_count=0

    def refresh(self,force=False):
        with self._lock:
            if not force and monotonic()-self._loaded<30:
                return
            rows=self.loader()
            recipes={}
            invalid=0
            for raw in rows:
                try:
                    recipe=normalize_recipe(raw)
                    if recipe['id'] in recipes: raise ValueError('Duplicate recipe ID')
                    recipes[recipe['id']]=recipe
                except (ValueError,KeyError,TypeError):
                    invalid+=1
            self._recipes=recipes
            self.invalid_count=invalid
            self._loaded=monotonic()

    def all(self):
        self.refresh()
        return deepcopy(list(self._recipes.values()))

    def get_recipe(self,recipe_id):
        self.refresh()
        if recipe_id not in self._recipes: raise DomainError('등록된 레시피를 찾을 수 없습니다.')
        return deepcopy(self._recipes[recipe_id])

    def get_recipe_catalog(self):
        return [{'id':r['id'],'title':r['title'],'aliases':r['aliases']} for r in self.all()]

    def get_ingredient_catalog(self):
        rows={i['ingredient_id']:{'id':i['ingredient_id'],'name':i['name'],'aliases':[],'allergens':sorted(ALLERGENS|{'seafood'})}
              for r in self.all() for i in r['ingredients']}
        return list(rows.values())

    def get_user_profile(self,user_id):
        p=self.workspace.read(user_id)['state']['profile']
        return {'id':user_id,'skill_level':LEVELS[p['exp']],'available_tools':[tool_id(n) for n in p['tools']],
                'tools_declared':bool(p['tools']),'excluded_allergens':[ALLERGY_LABELS.get(a,a) for a in p['allergy']],
                'preferences':p['pref'],'favorite_foods':p['avail'],'dietary_restrictions':[DIETS.get(d,d) for d in p['diet']],
                'preferred_max_minutes':15 if p['time'].startswith('15') else 30 if p['time'].startswith('30') else None,
                'other_preferences':p['other']}

    def get_user_context(self,user_id):
        state=self.workspace.read(user_id)['state']
        return {**self.get_user_profile(user_id),'pantry':[{'ingredient_id':key,**value} for key,value in state['stock'].items()]}

    def get_recipe_view(self,recipe_id,*,user_id,use_fridge=True):
        recipe=self.get_recipe(recipe_id)
        state=self.workspace.read(user_id)['state']
        present={state['aliases'].get(ingredient_id(n),ingredient_id(n)) for sh in state['fridge'] for n in sh}
        for i in recipe['ingredients']:
            i['inventory_status']=('in_fridge' if i['ingredient_id'] in present else 'missing') if use_fridge else 'not_checked'
            i['actions']=['shop'] if i['inventory_status']=='missing' else []
        return recipe

    def search_recipes(self,user_id,**conditions):
        return [{'recipe_id':r['id']} for r in self.all()]

    def find_substitutions(self,recipe_id,ingredient_id,*,user_id,**options):
        recipe=self.get_recipe(recipe_id)
        registry=getattr(self,'registry',None)
        if registry is None: return []
        return [{'replacement_ingredient_id':row['replacement_ingredient_id'],'reviewed_recipe':row['recipe'],'replacement_allergens':[a for i in row['recipe']['ingredients'] for a in i['allergens']]}
                for row in registry.changes(recipe_id,fingerprint(recipe)) if row['kind']=='substitute' and row['ingredient_id']==ingredient_id]
