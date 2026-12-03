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

    def test_custom_diet_survives_resume_without_becoming_an_automatic_filter(self):
        draft = {**self.draft, 'diet': ['채식', '저염식']}
        for step in (1, 2, 3):
            self.save(step, 'next', draft)
        self.assertEqual(pending_setup(self.session)['draft']['diet'], ['채식', '저염식'])
        self.save(4, 'next', draft)
        self.assertEqual(self.session.user_profile['diet'], ['채식'])
        self.assertEqual(self.session.user_profile['custom_diet'], ['저염식'])
