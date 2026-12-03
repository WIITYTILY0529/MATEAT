"""One conservative display/filter scale; source difficulty is never overwritten."""
import re

LABELS={'low':'하','medium':'중','high':'상','unknown':'미확인'}
WORDS={'low':{'하','쉬움','쉬운','쉽다','쉬워요','초급','초보','초보자','매우쉬움','초간단','간단','easy','veryeasy','beginner','simple','low'},
       'medium':{'중','중하','중상','보통','중급','약간어려움','medium','moderate','intermediate','normal'},
       'high':{'상','어려움','어려운','어렵다','고급','매우어려움','hard','difficult','advanced','high'}}


def value_code(value):
    if not isinstance(value,str):return None
    text=re.sub(r'\s+','',value).lower()
    text=re.sub(r'^(?:조리|요리|레시피)?난이도[:：=\-]?', '',text)
    text=text.strip('()[]:：.')
    for code,words in WORDS.items():
        if text in words:return code
    stars=re.findall(r'[★☆]+',text)
    star_code=None
    if len(stars)==1:
        seq=stars[0];filled=seq.count('★');total=len(seq)
        if total in (3,5) and filled:
            star_code=('low' if filled==1 else 'medium' if filled==2 else 'high') if total==3 else ('low' if filled<=2 else 'medium' if filled==3 else 'high')
        remainder=text.replace(seq,'').strip('()[]:：.')
        if remainder:
            word_code=next((k for k,v in WORDS.items() if remainder in v),None)
            if not word_code or word_code!=star_code:return None
        return star_code
    return None


def normalize_difficulty(recipe):
    value=recipe.get('difficulty')
    if not isinstance(value,dict):value={}
    code='unknown';reason='원문 난이도 미확인'
    if value.get('explicit') is True:
        raw,normalized=value_code(value.get('raw')),value_code(value.get('normalized'))
        if raw and normalized and raw!=normalized:
            reason='원문과 기존 정규화 표기 충돌'
        elif raw or normalized:
            code=raw or normalized;reason='원문 명시 난이도를 상·중·하로 통일'
        else:reason='표기 또는 척도 확인 필요'
    return {'code':code,'label':LABELS[code],'raw':value.get('raw'),'original_normalized':value.get('normalized'),'reason':reason,'rule_version':'difficulty-display-v1'}
