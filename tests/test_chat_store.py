import unittest
from uuid import uuid4
from unittest.mock import patch
from mateat import chat_store
from mateat.session import Session
from mateat.errors import InputError
from mateat.user_store import UserStoreError


class ChatPersistenceTests(unittest.TestCase):
    def data(self, thread=None):
        return {'conversation_id': thread or str(uuid4()), 'request_id': str(uuid4()), 'request': '두부로 뭐 해 먹지?', 'use_fridge': True}

    def test_demo_reopens_turns_context_isolated_and_old_actions_not_replayed(self):
        session=Session();session.start_demo();data=self.data()
        with patch('mateat.user_store.rpc') as rpc:
            ticket=chat_store.begin(session,data)
            session.exclusions['chat:'+data['conversation_id']]={'오이'}
            result={'answer':'두부구이예요.','cards':[{'recipe_id':'r','recipe_name':'두부구이'}],'results':[['propose_fridge_changes',{},{}]],'fridge_confirmation_id':'secret','search_page':{'id':'temporary'}}
            chat_store.finish(session,ticket,result=result)
            saved=chat_store.get_thread(session,data['conversation_id'])
            self.assertEqual(saved['turns'][0]['res']['answer'],result['answer'])
            self.assertNotIn('fridge_confirmation_id',saved['turns'][0]['res'])
            self.assertNotIn('search_page',saved['turns'][0]['res'])
            cached=chat_store.begin(session,data);self.assertTrue(cached['cached'])
            follow=self.data(data['conversation_id']);chat_store.begin(session,follow)
            self.assertEqual(len(session.history(follow['_conversation_context'])),2)
            self.assertEqual(session.exclusions[follow['_conversation_context']],{'오이'})
            self.assertEqual(session.candidates[follow['_conversation_context']][0]['recipe_id'],'r')
            other=self.data();chat_store.begin(session,other)
            self.assertEqual(session.history(other['_conversation_context']),[])
            self.assertNotEqual(follow['_conversation_context'],other['_conversation_context'])
            self.assertEqual(len(chat_store.list_threads(session)['threads']),2)
            session.switch_user(None);self.assertEqual(session.demo_chats,{})
            rpc.assert_not_called()

    def test_pending_and_failure_are_saved_without_automatic_model_retry(self):
        session=Session();session.start_demo();data=self.data();ticket=chat_store.begin(session,data)
        with self.assertRaises(UserStoreError):chat_store.begin(session,data)
        chat_store.finish(session,ticket,error='모델 요청 실패')
        self.assertEqual(chat_store.get_thread(session,data['conversation_id'])['turns'][0]['err'],'모델 요청 실패')
        self.assertTrue(chat_store.begin(session,data)['cached'])

    def test_member_operations_use_own_auth_and_invalid_identifiers_are_rejected(self):
        session=Session();session.auth={'access':'own','expires_at':9999999999}
        with patch('mateat.user_store.rpc',return_value={'threads':[]}) as rpc:
            chat_store.list_threads(session)
            rpc.assert_called_once_with(session.auth,'chat_list',{'p_offset':0})
        with self.assertRaises(InputError):chat_store.get_thread(session,'invalid')
        with self.assertRaises(UserStoreError):chat_store.list_threads(Session())
        with self.assertRaises(InputError):chat_store.begin(session,{**self.data(),'request_id':'invalid'})
        self.assertIsNone(chat_store.begin(session,{'request':'legacy request'}))


if __name__=='__main__':unittest.main()
