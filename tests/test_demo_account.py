import unittest
from unittest.mock import patch

from mateat.server import DemoHandler
from mateat.session import Session
from mateat.user_store import UserStoreError


class DemoAccountTest(unittest.TestCase):
    def test_demo_edits_stay_in_the_session_and_clear_on_logout(self):
        demo, another = Session(), Session()
        with patch('mateat.user_store.rpc') as rpc:
            demo.start_demo()
            self.assertEqual(DemoHandler.account(None, demo)['user']['demo'], True)
            self.assertIsNone(DemoHandler.account(None, demo)['user']['onboarding'])
            demo.save_profile({**demo.user_profile, 'name': 'Test cook'}, [], [], {})
            demo.save_language('en')
            demo.commit_fridge({'두부': (1, '개')})
            demo.complete_cooking('recipe-1', {}, True, 5, 'test')
            demo.complete_cooking('recipe-1', {}, False, None, None)
            demo.mark_recipe('recipe-1', 'favorite')
            demo.start_demo()
            self.assertEqual(demo.user_profile['name'], 'Test cook')
            self.assertEqual(demo.recipes['recipe-1']['rating'], 5)
            self.assertEqual(demo.favorites, {'recipe-1'})
            self.assertFalse(another.signed_in)
            self.assertFalse(another.recipes)
            self.assertNotIn('두부', another.fridge)
            demo.switch_user(None)
            self.assertFalse(demo.signed_in)
            self.assertFalse(demo.recipes)
            self.assertIsNone(DemoHandler.account(None, demo)['user'])
            rpc.assert_not_called()

    def test_demo_does_not_replace_an_authenticated_member(self):
        session = Session()
        session.auth = {'access': 'test'}
        with self.assertRaises(UserStoreError) as error:
            session.start_demo()
        self.assertEqual(error.exception.status, 409)
        self.assertFalse(session.demo)
        self.assertEqual(session.auth, {'access': 'test'})
