"""Bounded lexical catalog context; never silently invent IDs outside this scope."""
import re
from heapq import nsmallest


def bounded_catalog(rows, message, *, limit, preferred=(), keys):
    tokens=[w.casefold() for w in re.findall(r"[\w가-힣]+",message) if len(w)>1]
    wanted=set(preferred)
    def score(row):
        text=" ".join(str(row.get(k) or "") for k in keys).casefold()
        return (0 if row.get("id") in wanted else 1,-sum(token in text for token in tokens),str(row.get("id", "")))
    ordered=nsmallest(limit, rows, key=score)
    result=[]
    for row in ordered[:limit]:
        def compact(value):
            if isinstance(value,str):return value[:300]
            if isinstance(value,list):return [str(v)[:100] for v in value[:20]]
            return value
        result.append({k:compact(row[k]) for k in keys if k in row})
    return result,{"total":len(rows),"included":len(result),"truncated":len(rows)>limit}


def repository_catalog(repository, kind, message, *, limit, preferred, keys):
    """Bound the current Supabase catalog before including it in model context."""
    getter = repository.get_recipe_catalog if kind == "recipes" else repository.get_ingredient_catalog
    return bounded_catalog(getter(), message, limit=limit, preferred=preferred, keys=keys)
