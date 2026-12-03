"""Account-scoped chat persistence using authenticated, RLS-protected Supabase RPCs."""
from copy import deepcopy
from datetime import datetime, timezone
from uuid import UUID

from . import user_store
from .errors import InputError
from .user_store import UserStoreError


def uuid_text(value):
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise InputError('대화 식별자를 확인해 주세요.') from None


def require_member(session):
    if not session.signed_in:
        raise UserStoreError('로그인이 필요해요.', 401)


def call(session, name, args):
    require_member(session)
    if not session.demo:
        return user_store.rpc(session.token(), name, args)
    # Demo uses isolated server-session memory and never writes to another user's DB.
    threads = session.demo_chats
    if name == 'chat_list':
        rows = sorted(threads.values(), key=lambda x: x['updated'], reverse=True)
        offset = args.get('p_offset', 0)
        return {'threads': [{k: t[k] for k in ('id', 'title', 'updated')} | {'turn_count': len(t['turns'])} for t in rows[offset:offset+50]], 'has_more': len(rows)>offset+50}
    tid = args['p_thread']
    if name == 'chat_begin':
        thread = threads.setdefault(tid, {'id': tid, 'title': args['p_question'][:64], 'updated': '', 'turns': []})
        prior = next((t for t in thread['turns'] if t['request_id'] == args['p_request']), None)
        if prior:
            if prior.get('wait'):
                raise UserStoreError('이미 접수한 질문이에요.', 409)
            return {'cached': True, 'payload': {k: prior[k] for k in ('res', 'err', 'memory') if k in prior}}
        if any(t.get('wait') for t in thread['turns']):
            raise UserStoreError('이 대화의 이전 질문을 처리 중이에요.', 409)
        thread['turns'].append({'q': args['p_question'], 'fridge': args['p_fridge'], 'request_id': args['p_request'], 'wait': True, 'seq': len(thread['turns'])+1})
        thread['updated'] = datetime.now(timezone.utc).isoformat()
        return {'cached': False}
    if tid not in threads:
        raise UserStoreError('대화를 찾을 수 없어요.', 404)
    thread = threads[tid]
    if name == 'chat_get':
        rows = [t for t in thread['turns'] if args.get('p_before') is None or t['seq']<args['p_before']]
        selected = deepcopy(rows[-50:])
        for t in selected:
            if t.pop('wait', False):
                t['err'] = '처리가 완료되지 않았어요. 잠시 후 다시 열어 주세요.'
        return {k: thread[k] for k in ('id', 'title', 'updated')} | {'turns': selected, 'has_more': len(rows)>50, 'before': selected[0]['seq'] if selected else None}
    if name == 'chat_finish':
        turn = next((t for t in thread['turns'] if t['request_id']==args['p_request']), None)
        if not turn or not turn.get('wait'):
            raise UserStoreError('저장할 질문을 찾을 수 없어요.', 409)
        turn.update(args['p_payload']); turn.pop('wait', None)
        thread['updated'] = datetime.now(timezone.utc).isoformat()
        return {'saved': True}
    raise InputError('대화 요청을 확인해 주세요.')


def list_threads(session, offset=0):
    if not isinstance(offset, int) or not 0<=offset<=100000:
        raise InputError('목록 위치를 확인해 주세요.')
    return call(session, 'chat_list', {'p_offset': offset})


def get_thread(session, thread_id, before=None):
    if before is not None and (not isinstance(before, int) or before<=0):
        raise InputError('이전 메시지 위치를 확인해 주세요.')
    return call(session, 'chat_get', {'p_thread': uuid_text(thread_id), 'p_before': before})


def begin(session, data):
    if not data.get('conversation_id') or data.get('recipe_id'):
        return None
    tid, rid = uuid_text(data['conversation_id']), uuid_text(data.get('request_id'))
    q = data.get('request')
    if not isinstance(q, str) or not 1<=len(q.strip())<=1200:
        raise InputError('질문을 확인해 주세요.')
    ticket = {'thread': tid, 'request': rid}
    ticket.update(call(session, 'chat_begin', {'p_thread': tid, 'p_request': rid, 'p_question': q, 'p_fridge': data.get('use_fridge') is True}))
    if ticket['cached']:
        return ticket
    # Restore plain conversation text, never replay old tool calls or executable confirmations.
    saved = get_thread(session, tid)
    context = 'chat:' + tid
    completed = [t for t in saved['turns'] if t.get('res') and not t.get('err')][-session.MAX_TURNS:]
    session.turns[context] = [[{'role': 'user', 'content': t['q']}, {'role': 'assistant', 'content': t['res'].get('answer', '')[:6000]}] for t in completed]
    memory = completed[-1].get('memory') or {} if completed else {}
    session.exclusions[context] = {x for x in memory.get('exclusions', []) if isinstance(x, str) and len(x)<=100}
    session.candidates[context] = [
        {'recipe_id': c['recipe_id'], 'recipe_name': c['recipe_name']}
        for c in (completed[-1]['res'].get('cards', []) if completed else [])[:5]
        if isinstance(c, dict) and c.get('recipe_id') and c.get('recipe_name')]
    data['_conversation_context'] = context
    return ticket


def finish(session, ticket, result=None, error=None):
    if not ticket or ticket.get('cached'):
        return
    if error:
        payload = {'err': str(error)}
    else:
        # Historical results are read-only snapshots; ephemeral action IDs are never restored.
        payload = {'res': {k: deepcopy(result[k]) for k in ('answer', 'cards', 'status') if k in result}}
        payload['res']['results'] = []
        context = 'chat:' + ticket['thread']
        payload['memory'] = {'exclusions': sorted(session.exclusions.get(context, set())), 'candidates': session.candidates.get(context, [])}
    call(session, 'chat_finish', {'p_thread': ticket['thread'], 'p_request': ticket['request'], 'p_payload': payload, 'p_failed': bool(error)})
