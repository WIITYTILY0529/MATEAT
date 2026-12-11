"""Recipe browsing uses existing DB classification, profile safety and source/estimated time."""
from .cards import home_rows, add_fridge_amount_details, add_time_displays
from .catalog import exclusion_key
from .errors import InputError
from .recipe_store import RecipeStoreError, browse_categories, in_filter, query

CATEGORIES={'all':('전체','🍽️'),'rice':('밥·죽','🍚'),'noodles':('면','🍜'),'soup':('국·탕','🥣'),'stew':('찌개·전골','🍲'),'stir_fry':('볶음','🍳'),'braise':('조림','🥘'),'grill':('구이','🍖'),'steam':('찜·수육','♨️'),'fried':('튀김','🍤'),'pancake':('전·부침','🥞'),'pickle':('절임·김치','🥒'),'sauce':('소스·양념','🥫'),'salad':('무침·샐러드','🥗'),'dessert':('빵·디저트','🍪'),'drink':('음료','🥤'),'other':('기타','🍽️'),'unknown':('미분류','❔')}
CUISINES={'all':'모든 음식 문화','korean':'한식','western':'양식','japanese':'일식','chinese':'중식','southeast_asian':'동남아식','south_asian':'남아시아식','middle_eastern_mediterranean':'중동·지중해식','latin_american':'중남미식','other':'기타','unknown':'미분류'}


def browse(session, params):
    category=params.get('category','all');cuisine=params.get('cuisine','all');q=params.get('q','').strip()
    ingredient=params.get('ingredient','').strip()
    try: minutes=int(params.get('minutes','0'));offset=int(params.get('offset','0'))
    except (ValueError,TypeError):raise InputError('검색 조건을 확인해 주세요.') from None
    fridge=params.get('fridge','0');difficulty=params.get('difficulty','all')
    if difficulty not in ('all','low','medium','high','unknown') or category not in CATEGORIES or cuisine not in CUISINES or minutes not in (0,15,30,60) or not 0<=offset<=100000 or len(q)>80 or fridge not in ('0','1'):
        raise InputError('검색 조건을 확인해 주세요.')
    if len(ingredient)>100:
        raise InputError('재료 이름을 확인해 주세요.')
    ingredient_key = exclusion_key(ingredient) if ingredient else None
    facets=browse_categories()
    rows=[]
    fridge_on = fridge == '1'
    for row in home_rows(session, fridge_weight=4 if fridge_on else 0,
                         fridge_coverage_offset=0.5 if fridge_on else 0):
        if ingredient_key and not any(exclusion_key(name) == ingredient_key for name in row.get('art', ())):
            continue
        if difficulty!='all' and row.get('difficulty_info',{}).get('code','unknown')!=difficulty:continue
        facet=facets.get(row['recipe_id'],{})
        dish=facet.get('dish_type_code','unknown');culture=facet.get('cuisine_code','unknown')
        if category!='all' and dish!=category or cuisine!='all' and culture!=cuisine:continue
        if q and ''.join(q.split()).casefold() not in ''.join((row['recipe_name']+' '+(row.get('category') or '')).split()).casefold():continue
        if minutes:
            time=row['time'];duration=time['minutes'] if time['time_known'] else facet.get('estimated_cooking_max')
            if type(duration) is not int or duration>minutes:continue
        row['browse_cuisine']=CUISINES.get(culture,'미분류');rows.append(row)
    page=rows[offset:offset+24]
    add_fridge_amount_details(page, session)
    page=add_time_displays(page)
    if page and params.get('language') == 'en':
        ids = in_filter(row['recipe_id'] for row in page)
        try:
            translations = query('recipe_english_titles',
                                 f'select=recipe_id,source_title,english_title&recipe_id={ids}')
        except RecipeStoreError:
            translations = []
        titles = {(row['recipe_id'], row['source_title']): row['english_title'] for row in translations}
        for row in page:
            row['english_title'] = titles.get((row['recipe_id'], row['recipe_name']))
    return {'recipes':page,'total':len(rows),'has_more':offset+len(page)<len(rows),'next_offset':offset+len(page),
            'categories':[{'code':code,'label':label,'emoji':emoji} for code,(label,emoji) in CATEGORIES.items()], 'cuisines':CUISINES}
