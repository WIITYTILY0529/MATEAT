"""DB-neutral catalog lookup contract and a reusable local lexical index."""
import base64
from bisect import bisect_right
from copy import deepcopy
import hashlib
import json
import re
from typing import Protocol


class PagedCatalog(Protocol):
    def get_catalog_page(self, kind: str, *, query: str = '', limit: int = 40, cursor: str | None = None) -> dict: ...


def normalized(value):
    return re.sub(r'\s+', ' ', value.casefold()).strip()


class CatalogIndex:
    """Built once per immutable local catalog. Cursors are bound to revision and query."""
    def __init__(self, rows):
        self.rows = {row['id']: deepcopy(row) for row in rows}
        if len(self.rows) != len(rows):
            raise ValueError('Duplicate catalog IDs')
        self.ids = sorted(self.rows)
        self.text = {key: normalized(' '.join(str(value) for value in row.values())) for key, row in self.rows.items()}
        self.postings = {}
        for key, text in self.text.items():
            for gram in {text[i:i+2] for i in range(len(text)-1)}:
                self.postings.setdefault(gram, set()).add(key)
        self.revision = hashlib.sha256(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20]

    def matching(self, query):
        if not query:
            return set(self.ids)
        if len(query) < 2:
            return {key for key, text in self.text.items() if query in text}
        postings = [self.postings.get(query[i:i+2], set()) for i in range(len(query)-1)]
        candidates = set(min(postings, key=len))
        for matches in postings:
            candidates.intersection_update(matches)
        return {key for key in candidates if query in self.text[key]}

    def page(self, *, query='', limit=40, cursor=None):
        if type(limit) is not int or not 1 <= limit <= 100 or not isinstance(query, str) or len(query) > 200:
            raise ValueError('Invalid lookup limits')
        query = normalized(query)
        query_hash = hashlib.sha256(query.encode()).hexdigest()[:20]
        matched = sorted(self.matching(query)) if query else self.ids
        start = 0
        if cursor:
            try:
                if not isinstance(cursor, str) or len(cursor) > 1000:
                    raise ValueError()
                token = json.loads(base64.urlsafe_b64decode(cursor + '=' * (-len(cursor) % 4)))
                if (token['v'], token['r'], token['q']) != (1, self.revision, query_hash) or not isinstance(token['last'], str):
                    raise ValueError()
                if token['last'] not in self.rows:
                    raise ValueError()
                start = bisect_right(matched, token['last'])
            except (ValueError, KeyError, TypeError, UnicodeError) as exc:
                raise ValueError('Cursor does not match this query and catalog') from exc
        selected = matched[start:start+limit]
        next_cursor = None
        if start + len(selected) < len(matched):
            token = {'v': 1, 'r': self.revision, 'q': query_hash, 'last': selected[-1]}
            next_cursor = base64.urlsafe_b64encode(json.dumps(token, separators=(',', ':')).encode()).decode().rstrip('=')
        return {'items': [deepcopy(self.rows[key]) for key in selected], 'total': len(matched),
                'next_cursor': next_cursor, 'revision': self.revision, 'ranking': 'lexical_catalog_lookup',
                'recommendation_gates_applied': False}

    def context(self, message, *, limit, preferred):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('Invalid context limit')
        tokens = [normalized(token) for token in re.findall(r'[\w가-힣]+', message) if len(token) > 1]
        wanted = set(preferred) & self.rows.keys()
        candidates = set(wanted)
        for token in tokens:
            candidates.update(self.matching(token))
        ranked = sorted(candidates, key=lambda key: (key not in wanted, -sum(token in self.text[key] for token in tokens), key))[:limit]
        present = set(ranked)
        for key in self.ids:
            if len(ranked) >= limit:
                break
            if key not in present:
                ranked.append(key)
        return [deepcopy(self.rows[key]) for key in ranked], {'total': len(self.rows), 'included': len(ranked), 'truncated': len(self.rows) > limit}
