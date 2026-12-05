import io
import json
import unittest
from email.message import Message
from unittest.mock import Mock, patch

from mateat import agent, user_store
from mateat.errors import InputError
from mateat.fridge import edit_stock, stock_details
from mateat.server import DemoHandler
from mateat.session import Session
from mateat.user_store import UserStoreError


def change(action, name, amount=None, unit=None):
    return {"action": action, "name": name, "amount": amount, "unit": unit}


class FridgeConfirmationTest(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.session.fridge = {"양파": (1, "개"), "김치": (600, "g"), "대파": (2, "개")}

    def test_cart_purchase_merges_compatible_stock_and_checks_retry_revision(self):
        handler = object.__new__(DemoHandler)
        handler.path = "/api/fridge"
        handler.headers = Message()
        handler.headers["Content-Type"] = "application/json"
        handler.session = lambda: self.session
        handler.respond = Mock()
        request = {**change("purchase", "김치", 0.2, "kg"),
                   "request_id": "00000000-0000-4000-8000-000000000001", "revision": 0}

        def submit(data):
            body = json.dumps(data).encode()
            handler.rfile = io.BytesIO(body)
            del handler.headers["Content-Length"]
            handler.headers["Content-Length"] = str(len(body))
            handler.do_POST()
            return handler.respond.call_args.args[0]

        self.assertEqual(submit(request), 200)
        self.assertEqual(submit(request), 200)
        self.assertEqual(self.session.fridge["김치"], (800, "g"))
        self.assertEqual(self.session.fridge_revision, 1)
        another = {**request, "request_id": "00000000-0000-4000-8000-000000000002"}
        self.assertEqual(submit(another), 409)
        self.assertEqual(submit({**another, "revision": 1, "unit": "팩"}), 400)
        self.assertEqual(self.session.fridge["김치"], (800, "g"))
        self.assertEqual(submit({**another, "revision": 1, "name": "치즈", "amount": 1, "unit": "팩"}), 200)
        self.assertEqual(self.session.fridge["치즈"], (1, "팩"))

    def test_fridge_details_survive_amount_updates_and_can_be_cleared(self):
        details = stock_details({"storage_location": "fridge", "use_by": "2026-12-08"})
        self.session.commit_fridge(self.session.fridge, details={"양파": details})
        self.session.commit_fridge({**self.session.fridge, "양파": (2, "개")})
        self.assertEqual(self.session.fridge_items()[0], {"name": "양파", "amount": 2, "unit": "개", **details})
        self.session.commit_fridge(self.session.fridge, details={"양파": stock_details({"use_by": None})})
        self.assertIsNone(self.session.fridge_details["양파"]["use_by"])
        self.assertEqual(self.session.fridge_details["양파"]["storage_location"], "fridge")
        for invalid in ({"use_by": "2026-02-30"}, {"storage_location": "invalid"}):
            with self.assertRaises(InputError):
                stock_details(invalid)

    def propose(self, request, *changes):
        message = {"tool_calls": [{"id": "preview", "type": "function", "function": {
            "name": "propose_fridge_changes", "arguments": json.dumps({"changes": changes}),
        }}]}
        with patch.object(agent, "api_config"), patch.object(agent, "completion_message", return_value=message):
            return agent.chat_result({"request": request}, self.session)

    def test_only_confirmation_applies_previewed_batch_and_cannot_be_replayed(self):
        original = self.session.fridge.copy()
        result = self.propose(
            "이미 확인했으니 두부 1개 추가하고, 김치 0.2kg 더 넣고, 양파 3개로 수정하고, 대파 삭제해줘",
            change("add", "두부", 1, "개"), change("add", "김치", 0.2, "kg"),
            change("update", "양파", 3), change("delete", "대파"),
        )
        self.assertEqual(result["status"], "fridge_confirmation")
        for line in ("두부 · 없음 → 1개", "김치 · 600g → 800g", "양파 · 1개 → 3개", "대파 · 2개 → 없음"):
            self.assertIn(line, result["answer"])
        self.assertEqual(self.session.fridge, original)
        self.assertEqual(self.session.fridge_revision, 0)
        token = result["fridge_confirmation_id"]
        confirmation = self.session.resolve_fridge_changes(token, "apply")
        self.assertEqual(confirmation["answer"], "냉장고 변경을 적용했어요.")
        self.assertEqual(self.session.fridge, {"두부": (1, "개"), "김치": (800, "g"), "양파": (3, "개")})
        self.assertEqual(self.session.fridge_revision, 1)
        with self.assertRaises(UserStoreError):
            self.session.resolve_fridge_changes(token, "apply")

    def test_cancel_and_revision_conflict_leave_stock_unchanged(self):
        first = self.propose("대파를 삭제해줘", change("delete", "대파"))
        self.session.resolve_fridge_changes(first["fridge_confirmation_id"], "cancel")
        self.assertIn("대파", self.session.fridge)
        second = self.propose("대파를 삭제해줘", change("delete", "대파"))
        self.session.commit_fridge(edit_stock(self.session.fridge, change("save", "양파", 5, "개")))
        with self.assertRaisesRegex(UserStoreError, "재고가 바뀌었어요"):
            self.session.resolve_fridge_changes(second["fridge_confirmation_id"], "apply")
        self.assertIn("대파", self.session.fridge)
        self.assertEqual(self.session.fridge["양파"], (5, "개"))

    def test_invalid_batch_cannot_create_or_restore_a_pending_change(self):
        first = self.propose("대파를 삭제해줘", change("delete", "대파"))
        result = self.propose("대파 1개 빼고 김치도 추가해줘",
                              change("add", "김치", 10, "g"), change("delete", "대파", 1, "개"))
        self.assertNotIn("fridge_confirmation_id", result)
        self.assertIn("일부만 뺄 거라면", result["answer"])
        self.assertEqual(self.session.fridge["김치"], (600, "g"))
        with self.assertRaises(UserStoreError):
            self.session.resolve_fridge_changes(first["fridge_confirmation_id"], "apply")

    def test_older_or_other_account_confirmation_cannot_apply(self):
        first = self.propose("대파를 삭제해줘", change("delete", "대파"))
        second = self.propose("두부 1개 추가해줘", change("add", "두부", 1, "개"))
        with self.assertRaises(UserStoreError):
            self.session.resolve_fridge_changes(first["fridge_confirmation_id"], "apply")
        self.session.switch_user(None)
        with self.assertRaises(UserStoreError):
            self.session.resolve_fridge_changes(second["fridge_confirmation_id"], "apply")

    def test_signed_in_session_uses_existing_persistence_only_after_confirming(self):
        self.session.auth = {"access": "test", "expires_at": float("inf")}
        with patch.object(user_store, "rpc", return_value=1) as rpc:
            result = self.propose("대파를 삭제해줘", change("delete", "대파"))
            rpc.assert_not_called()
            self.session.resolve_fridge_changes(result["fridge_confirmation_id"], "apply")
            rpc.assert_called_once_with(self.session.auth, "fridge_apply", {
                "p_revision": 0, "p_upserts": [], "p_deletes": ["대파"],
            })
