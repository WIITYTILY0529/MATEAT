import unittest
from unittest.mock import patch

from mateat import user_store
from mateat.errors import InputError
from mateat.onboarding import pending_setup, save_setup
from mateat.session import Session


class OnboardingTest(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.session.auth = {"new_profile_setup": True}
        self.session.profile = {"username": "newcook", "preferred_foods": [], "disliked_ingredients": ["오이"]}
        self.draft = {"name": "미나", "exp": "중급", "pref": ["한식"], "allergy": ["견과류"], "avail": ["두부"]}

    def save(self, step, action, draft=None):
        def persist(profile, liked, disliked, cuisines):
            self.session.user_profile = profile
            self.session.profile["preferred_foods"] = liked
            self.assertEqual(disliked, ["오이"])
        with patch.object(self.session, 'save_profile', side_effect=persist) as write:
            save_setup(self.session, {"step": step, "action": action, "draft": self.draft if draft is None else draft})
        return write.call_count

    def test_custom_time_choices_survive_pause_and_completion(self):
        self.draft.update(time="45분 이내", time_options=["45분 이내", "90분 이내"])
        self.save(1, "next")
        self.save(2, "pause")
        self.assertEqual(pending_setup(self.session)["draft"]["time_options"], ["45분 이내", "90분 이내"])
        for step in (2, 3, 4):
            self.save(step, "next")
        self.assertEqual(self.session.user_profile["time"], "45분 이내")
        self.assertEqual(self.session.user_profile["time_options"], ["45분 이내", "90분 이내"])

    def test_signup_marker_is_sent_to_supabase_and_read_from_session(self):
        response = {"access_token": "test", "refresh_token": "test",
                    "user": {"user_metadata": {"mateat_new_profile_setup": True}}}
        with patch.object(user_store, '_post', return_value=response) as post:
            self.assertTrue(user_store.sign_up('newcook', 'test-password')['new_profile_setup'])
        self.assertEqual(post.call_args.args[1]['data'], {"mateat_new_profile_setup": True})

    def test_existing_member_is_not_prompted(self):
        self.session.auth = {"new_profile_setup": False}
        self.assertIsNone(pending_setup(self.session))
        self.assertEqual(self.save(1, "next"), 0)

    def test_pause_resume_and_commit_preferences(self):
        self.assertEqual(self.save(1, "next"), 1)
        self.assertFalse(pending_setup(self.session)["resume_on_login"])
        self.assertEqual(self.save(2, "pause"), 1)
        self.assertEqual(pending_setup(self.session)["step"], 2)
        self.assertTrue(pending_setup(self.session)["resume_on_login"])
        self.assertEqual(pending_setup(self.session)["draft"]["name"], "미나")
        self.assertEqual(self.session.user_profile["name"], "")
        for step in (2, 3, 4):
            self.assertEqual(self.save(step, "next"), 1)
            if step < 4:
                self.assertFalse(pending_setup(self.session)["resume_on_login"])
        self.assertIsNone(pending_setup(self.session))
        self.assertEqual(self.session.user_profile["available_ingredients"], ["두부"])
        self.assertEqual(self.session.user_profile["allergy"], ["견과류"])
        self.assertEqual(self.session.profile["preferred_foods"], ["한식"])

    def test_skip_advances_only_one_step_and_preserves_saved_fields(self):
        with self.assertRaises(InputError):
            self.save(1, "next", {})
        self.assertEqual(self.save(1, "skip", {'name': 'Unsaved'}), 1)
        self.assertEqual(pending_setup(self.session)["step"], 2)
        self.assertEqual(pending_setup(self.session)["draft"]["name"], '')
        self.save(2, 'next', {'pref': ['한식']})
        self.save(3, 'skip', {'allergy': ['견과류']})
        self.assertEqual(pending_setup(self.session)["step"], 4)
        self.save(4, 'skip', {'avail': ['두부']})
        self.assertIsNone(pending_setup(self.session))
        self.assertEqual(self.session.user_profile["name"], "newcook")
        self.assertEqual(self.session.profile['preferred_foods'], ['한식'])
        self.assertEqual(self.session.user_profile['allergy'], [])
        self.assertEqual(self.session.user_profile['available_ingredients'], [])

    def test_completed_setup_saves_selected_default_stock_once(self):
        self.session.fridge = {"양파": (3, "개")}
        self.session.fridge_details = {"양파": {"use_by": "2026-12-30"}}
        self.draft["avail"] = ["밥", "계란", "김치", "두부", "양파", "스팸", "테스트 재료", "두부"]
        for step in (1, 2, 3):
            self.save(step, "next")
        with patch.object(self.session, "token", return_value=self.session.auth), \
                patch.object(self.session, "load"), \
                patch.object(user_store, "rpc", return_value=1) as rpc:
            self.save(4, "pause")
            rpc.assert_not_called()
            self.save(4, "next")
            self.assertEqual(self.save(4, "next"), 0)
        rpc.assert_called_once()
        self.assertEqual(rpc.call_args.args[1], "fridge_apply")
        change = rpc.call_args.args[2]
        self.assertEqual(change["p_deletes"], [])
        self.assertEqual({row["name"]: (row["amount"], row["unit"]) for row in change["p_upserts"]},
                         {"밥": (420, "g"), "계란": (6, "개"), "김치": (600, "g"),
                          "두부": (300, "g"), "스팸": (200, "g"), "테스트 재료": (1, "개")})
        self.assertEqual(self.session.fridge["양파"], (3, "개"))
        self.assertEqual(self.session.fridge_details["양파"]["use_by"], "2026-12-30")
        dates = self.session.user_profile["onboarding_fridge_review_dates"]
        self.assertEqual(set(dates), set(self.session.fridge) - {"양파"})
        self.assertLess(dates["밥"]["date"], dates["계란"]["date"])
        self.assertEqual(dates["계란"]["created_at"], self.session.fridge_details["계란"]["created_at"])
        self.assertTrue(all("use_by" not in row for row in change["p_upserts"]))

    def test_profile_save_retry_does_not_add_the_same_stock_twice(self):
        self.session.fridge = {}
        for step in (1, 2, 3):
            self.save(step, "next")
        request = {"step": 4, "action": "next", "draft": self.draft}
        with patch.object(self.session, "token", return_value=self.session.auth), \
                patch.object(self.session, "load"), \
                patch.object(user_store, "rpc", return_value=1) as rpc:
            with patch.object(self.session, "save_profile", side_effect=OSError):
                with self.assertRaises(OSError):
                    save_setup(self.session, request)
            self.assertEqual(pending_setup(self.session)["step"], 4)
            self.save(4, "next")
        rpc.assert_called_once()
        self.assertEqual(self.session.fridge, {"두부": (300, "g")})
        self.assertIn("두부", self.session.user_profile["onboarding_fridge_review_dates"])

    def test_custom_diet_survives_resume_without_becoming_an_automatic_filter(self):
        draft = {**self.draft, 'diet': ['채식', '저염식']}
        for step in (1, 2, 3):
            self.save(step, 'next', draft)
        self.assertEqual(pending_setup(self.session)['draft']['diet'], ['채식', '저염식'])
        self.save(4, 'next', draft)
        self.assertEqual(self.session.user_profile['diet'], ['채식'])
        self.assertEqual(self.session.user_profile['custom_diet'], ['저염식'])
