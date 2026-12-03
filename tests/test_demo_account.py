import unittest
from unittest.mock import patch

from mateat.fridge import DEFAULT_FRIDGE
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
            self.assertEqual(another.fridge, DEFAULT_FRIDGE)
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


class FavoriteCardTest(unittest.TestCase):
    def test_star_can_favorite_an_uncooked_recipe_and_preserves_book_details(self):
        demo=Session();demo.start_demo()
        with patch('mateat.user_store.rpc') as rpc:
            demo.mark_recipe('new','favorite')
            self.assertEqual(demo.favorites,{'new'})
            self.assertEqual(demo.recipes['new']['cook_count'],0)
            self.assertIsNone(demo.recipes['new']['saved_at'])
            demo.complete_cooking('new',demo.fridge,True,5,'메모')
            demo.mark_recipe('new','unfavorite')
            self.assertEqual(demo.favorites,set())
            self.assertEqual(demo.recipes['new']['rating'],5)
            self.assertEqual(demo.recipes['new']['note'],'메모')
            self.assertEqual(demo.recipes['new']['cook_count'],1)
            self.assertTrue(demo.recipes['new']['saved_at'])
            self.assertEqual(DemoHandler.account(None,demo)['favorite_ids'],[])
            demo.mark_recipe('new','favorite')
            self.assertEqual(DemoHandler.account(None,demo)['favorite_ids'],['new'])
            rpc.assert_not_called()

    def test_retracted_second_cook_change_is_not_applied(self):
        demo=Session();demo.start_demo()
        self.assertFalse(demo.complete_cooking('recipe',demo.fridge,False,None,None))
        self.assertFalse(demo.complete_cooking('recipe',demo.fridge,False,None,None))
        self.assertTrue(demo.complete_cooking('recipe',demo.fridge,False,None,None))
