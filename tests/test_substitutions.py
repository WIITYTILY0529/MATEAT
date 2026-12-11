import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from mateat import agent, catalog
from mateat.cards import recipe_card
from mateat.cooking_usage import classify_cooking_usage
from mateat.answer_api import AnswerAPIError
from mateat.session import Session


def recipe(recipe_id, name, ingredient, step, *, substitutions=(), aliases=(), role="seasoning"):
    return {
        "recipe_id": recipe_id, "recipe_name": name, "aliases": aliases,
        "category": "고기요리", "cuisine": "한식",
        "ingredients": [{"name": ingredient, "normalized_name": ingredient, "role": role}],
        "steps": [{"order": 1, "text": "재료를 준비한다."}, {"order": 2, "text": step}],
        "substitutions": list(substitutions),
    }


def entry(ingredient, *options):
    return {"original_ingredient": ingredient, "substitutes": list(options), "evidence_text": "테스트용 원문 근거"}


class SubstitutionTest(unittest.TestCase):
    def setUp(self):
        self.pork = recipe("pork", "통 삼겹살 수육", "흑설탕",
                           "냄비에 물을 넣고 진간장, 흑설탕을 넣어 센 불에 올린다.",
                           substitutions=[entry("통 삼겹살", "목살")])
        self.dip = recipe("dip", "명란 비빔밥", "오이", "오이를 토핑으로 올린다.",
                          substitutions=[entry("오이", "아보카도"), entry("오이", "깻잎", "단무지")])
        self.dip["category"] = "비빔밥/한그릇"
        self.other = recipe("other", "돼지고기 수육", "양파", "냄비에서 양파와 함께 삶는다.")
        self.session = Session()
        self.session.fridge = {"설탕": (100, "g"), "단무지": (30, "g"), "꿀": (60, "g")}
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(catalog, "list_recipes", return_value=[self.pork, self.dip, self.other]))
        stack.enter_context(catalog.recipe_catalog())
        stack.enter_context(patch.object(agent, "api_config"))

    def chat(self, ingredient, recipe_id, *, use_fridge=True, exclude=()):
        call = {"tool_calls": [{"id": "sub", "type": "function", "function": {
            "name": "lookup_substitution",
            "arguments": json.dumps({"ingredient": ingredient, "exclude_ingredients": list(exclude)}),
        }}]}
        with patch.object(agent, "completion_message", side_effect=[call, {"content": ""}]):
            response = agent.chat_result(
                {"request": f"{ingredient} 없으면 어떻게 해?", "recipe_id": recipe_id, "use_fridge": use_fridge},
                self.session,
            )
        return response["results"][0][2], response["answer"]

    def test_original_candidates_in_stock_come_first_in_chat_and_card(self):
        data, answer = self.chat("오이", "dip")
        self.assertEqual(data["substitutions"][0]["substitutes"], ["단무지", "깻잎"])
        self.assertEqual(data["substitutions"][0]["available_substitutes"], ["단무지"])
        self.assertEqual(data["substitutions"][0]["evidence_text"], "테스트용 원문 근거")
        self.assertEqual(data["fridge_candidates"], [])
        self.assertIn("냉장고에 단무지", answer)
        card = recipe_card("dip", self.session, use_fridge=True)["ingredients"][0]
        self.assertEqual(card["substitutes"], ["단무지", "아보카도", "깻잎"])
        self.assertEqual(card["available_substitutes"], ["단무지"])

    def test_branded_pollock_roe_is_not_a_substitute_for_pollock_roe(self):
        dish = recipe("roe", "명란 비빔밥", "명란젓", "명란젓을 넣는다.",
                      substitutions=[entry("명란젓", "분란 명란젓", "저염 명란", "아보카도")])
        with patch.object(catalog, "list_recipes", return_value=[dish]), catalog.recipe_catalog():
            source = catalog.lookup_substitution("roe", "명란젓")
            self.assertEqual(source["substitutions"][0]["substitutes"], ["아보카도"])
            result = catalog.resolve_substitution("roe", "명란젓", fridge={"분란 명란젓": (100, "g")})
            self.assertNotIn("분란 명란젓", [row["name"] for row in result["fridge_candidates"]])

    def test_product_names_are_equivalent_but_different_ingredient_types_remain_distinct(self):
        for name in ("국산 양배추", "국산양배추"):
            self.assertEqual(catalog.substitution_key(name), catalog.substitution_key("양배추"))
        self.assertEqual(catalog.substitution_key("브랜드 진간장"), catalog.substitution_key("진간장"))
        for left, right in (("땅콩버터", "버터"), ("연두부", "두부"), ("국간장", "진간장")):
            self.assertNotEqual(catalog.substitution_key(left), catalog.substitution_key(right))

    def test_tofu_type_candidate_depends_on_cooking_method_and_exposes_evidence(self):
        soup = recipe("soup-tofu", "두부찌개", "두부", "두부를 국물에 넣고 끓인다.", role="main")
        fried = recipe("fried-tofu", "두부구이", "두부", "두부를 팬에서 노릇하게 굽는다.", role="main")
        stock = {"연두부": (300, "g"), "국산 두부": (300, "g")}
        with patch.object(catalog, "list_recipes", return_value=[soup, fried]), catalog.recipe_catalog():
            result = catalog.resolve_substitution("soup-tofu", "두부", fridge=stock, include_alternatives=False)
            self.assertEqual([row["name"] for row in result["fridge_candidates"]], ["연두부"])
            self.assertEqual(result["fridge_candidates"][0]["step_order"], 2)
            self.assertIn("국물", result["fridge_candidates"][0]["evidence"])
            result = catalog.resolve_substitution("fried-tofu", "두부", fridge=stock, include_alternatives=False)
            self.assertEqual(result["fridge_candidates"], [])

    def test_specific_replacement_question_keeps_complete_grounded_answer_and_no_other_dishes(self):
        messages = [
            {"tool_calls": [{"id": "sub", "type": "function", "function": {
                "name": "lookup_substitution", "arguments": json.dumps({"ingredient": "오이"})}}]},
            {"tool_calls": [{"id": "detail", "type": "function", "function": {
                "name": "get_recipe_details", "arguments": json.dumps({"recipe_id": "dip"})}}]},
            {"content": "지금 단계에서는:"},
        ]
        with patch.object(agent, "completion_message", side_effect=messages):
            result = agent.chat_result({"request": "오이 대신 쪽파를 써도 돼? 지금 단계에서 어떻게 해?",
                                        "recipe_id": "dip", "use_fridge": False}, self.session)
        substitution = result["results"][0][2]
        self.assertEqual(substitution["alternatives"], [])
        self.assertEqual(result["answer"], substitution["grounded_summary"])
        self.assertNotIn("지금 단계에서는:", result["answer"])

    def test_unstocked_source_uses_fridge_rules_on_the_selected_original(self):
        dish = recipe("omelette", "오므라이스", "애호박", "애호박을 잘게 썰어 양파와 함께 볶는다.",
                      substitutions=[entry("애호박", "가지")], role="vegetable")
        self.session.fridge = {name: (100, "g") for name in ("피망", "느타리버섯", "쥬키니호박")}
        summary = {key: value for key, value in dish.items() if key not in {"steps", "substitutions"}}
        with patch.object(catalog, "list_chat_summaries", return_value=[summary]), \
                patch.object(catalog, "list_recipe_records", return_value=[dish]) as records, \
                patch.object(catalog, "list_recipe_titles") as titles, catalog.recipe_catalog(chat=True):
            catalog.load_recipe_summaries(["omelette"])
            data, answer = self.chat("애호박", "omelette")
        records.assert_called_once_with(["omelette"])
        titles.assert_not_called()
        self.assertEqual(data["substitutions"][0]["available_substitutes"], [])
        self.assertEqual([row["name"] for row in data["fridge_candidates"]], ["쥬키니호박"])
        self.assertIn("원문 대체재는 현재 냉장고에 없어요.", answer)
        self.assertIn("쥬키니호박", answer)

    def test_source_only_reference_when_both_fridge_branches_are_empty(self):
        self.session.fridge = {"요구르트": (1, "개")}
        data, answer = self.chat("오이", "dip")
        self.assertFalse(data["fridge_candidates"])
        self.assertTrue(data["substitutions"])
        self.assertIn("현재 냉장고에서 조리 용도에 맞는 대체재를 확인하지 못했어요.", answer)

    def test_unlisted_ingredient_does_not_trigger_recommendations(self):
        data, answer = self.chat("애호박", "dip")
        self.assertEqual(data["kind"], "unlisted")
        self.assertFalse(data["fridge_candidates"] or data["substitutions"] or data["alternatives"])
        self.assertIn("재료 목록", answer)

    def test_no_candidate_explanation_uses_the_selected_recipes_whipping_step(self):
        pudding = recipe("pudding", "바나나푸딩", "생크림", "생크림에 설탕을 넣고 휘핑한다.", role="main")
        self.session.fridge = {"우유": (500, "ml")}
        with patch.object(catalog, "list_recipes", return_value=[pudding]), catalog.recipe_catalog():
            data, answer = self.chat("생크림", "pudding")
            without_fridge, source_answer = self.chat("생크림", "pudding", use_fridge=False)
        self.assertFalse(data["substitutions"] or data["fridge_candidates"])
        self.assertIn("**원문 2단계**", answer)
        self.assertIn("같은 방식으로 휘핑", answer)
        self.assertIn("**같은 역할을 할 대체재를 확인하지 못했어요.**\n\n", answer)
        self.assertNotIn("우유", answer)
        self.assertFalse(without_fridge["fridge_checked"] or without_fridge["fridge_candidates"])
        self.assertIn("원문 2단계", source_answer)
        self.assertIn("같은 방식으로 휘핑", source_answer)
        self.assertIn("선택한 원문에서", source_answer)
        self.assertNotIn("냉장고에서", source_answer)

    def test_no_candidate_explains_how_to_finish_when_butter_is_only_added_at_the_end(self):
        finish = ("전복이 거의 다 익어갈 때쯤 버터를 마지막에 넣는다. "
                  "불을 약하게 줄이고 버터가 녹으면 빠르게 섞어 버터 향을 입힌다.")
        abalone = recipe("abalone", "전복버터구이", "버터", finish)
        with patch.object(catalog, "list_recipes", return_value=[abalone]), catalog.recipe_catalog():
            data, answer = self.chat("버터", "abalone", exclude=["버터"])
            abalone["steps"][0]["text"] = "팬에 버터를 두르고 전복을 익힌다."
            _, two_uses = self.chat("버터", "abalone", exclude=["버터"])
        self.assertFalse(data["substitutions"] or data["fridge_candidates"])
        self.assertIn("\n\n**버터 없이 마무리하려면**", answer)
        self.assertIn("충분히 익힌 뒤", answer)
        self.assertIn("약불에서 빠르게 섞어", answer)
        self.assertNotIn("버터 없이 마무리하려면", two_uses)

    def test_same_menu_is_used_after_cooking_rule_candidates_are_exhausted(self):
        similar = recipe("similar", "전기밥솥 수육", "흑설탕", "흑설탕을 넣고 삶는다.",
                         substitutions=[entry("흑설탕", "황설탕", "올리고당")], aliases=[self.pork["recipe_name"]])
        self.session.fridge = {"올리고당": (30, "g")}
        with patch.object(catalog, "list_recipes", return_value=[self.pork, similar]), catalog.recipe_catalog():
            data, _ = self.chat("흑설탕", "pork")
        self.assertEqual(data["kind"], "same_menu")
        self.assertEqual(data["alternatives"][0]["substitutions"][0]["substitutes"], ["올리고당", "황설탕"])
        self.assertEqual(data["fridge_candidates"], [])

    def test_fridge_candidates_also_show_recipes_without_the_missing_ingredient(self):
        with_sugar = recipe("with-sugar", "흑설탕 수육", "흑설탕", "흑설탕을 넣고 삶는다.",
                            substitutions=[entry("흑설탕", "설탕")], aliases=[self.pork["recipe_name"]])
        with patch.object(catalog, "list_recipes", return_value=[self.pork, with_sugar, self.other]), \
                catalog.recipe_catalog():
            data, answer = self.chat("흑설탕", "pork")
        self.assertEqual(data["substitutions"], [])
        self.assertEqual([item["name"] for item in data["fridge_candidates"]], ["설탕"])
        self.assertEqual(data["kind"], "without")
        self.assertEqual([item["recipe_id"] for item in data["alternatives"]], ["other"])
        self.assertIn("대체 후보", answer)
        self.assertIn("분량은 확인이 필요", answer)
        self.assertIn("흑설탕 없이 만드는 다른 레시피", answer)

    def test_fridge_candidates_survive_unavailable_alternative_recipes(self):
        with patch.object(catalog, "list_recipe_records", return_value=[self.pork]), \
                patch.object(catalog, "list_chat_summaries", side_effect=catalog.RecipeStoreError("offline")), \
                catalog.recipe_catalog(chat=True):
            data, answer = self.chat("흑설탕", "pork")
        self.assertEqual([item["name"] for item in data["fridge_candidates"]], ["설탕"])
        self.assertEqual(data["alternatives"], [])
        self.assertNotIn("다른 레시피", answer)

    def test_fridge_off_keeps_original_order_and_omits_inferred_candidates(self):
        data, _ = self.chat("오이", "dip", use_fridge=False)
        self.assertEqual(data["substitutions"][0]["substitutes"], ["아보카도"])
        self.assertEqual(data["substitutions"][1]["available_substitutes"], [])
        fallback, _ = self.chat("흑설탕", "pork", use_fridge=False)
        self.assertEqual(fallback["fridge_candidates"], [])
        self.assertEqual(fallback["alternatives"][0]["recipe_id"], "other")

    def test_exclusions_and_empty_stock_block_inferred_candidates(self):
        self.session.fridge = {"흰설탕": (100, "g"), "설탕": (0, "g"), "꿀": (50, "g")}
        data, _ = self.chat("흑설탕", "pork", exclude=["설탕"])
        self.assertEqual(data["fridge_candidates"], [])
        self.assertEqual(data["alternatives"][0]["recipe_id"], "other")

    def test_soy_sauce_rule_uses_only_the_supported_family(self):
        sauce = recipe("sauce", "소고기 장조림", "진간장", "진간장을 넣은 국물을 끓인다.")
        self.session.fridge = {"국간장": (100, "ml"), "양조간장": (100, "ml")}
        with patch.object(catalog, "list_recipes", return_value=[sauce]), catalog.recipe_catalog():
            data, _ = self.chat("진간장", "sauce")
        self.assertEqual([item["name"] for item in data["fridge_candidates"]], ["양조간장"])

    def test_wrong_cooking_context_does_not_enable_sugar_rule(self):
        baked = recipe("baked", "쿠키", "흑설탕", "흑설탕을 반죽에 넣고 오븐에 굽는다.")
        with patch.object(catalog, "list_recipes", return_value=[baked]), catalog.recipe_catalog():
            data, _ = self.chat("흑설탕", "baked")
        self.assertEqual(data["fridge_candidates"], [])

    def test_diet_blocks_inferred_candidates(self):
        self.session.user_profile["allergy"] = ["설탕"]
        data, _ = self.chat("흑설탕", "pork")
        self.assertEqual(data["fridge_candidates"], [])

    def test_checks_full_fridge_with_aliases_and_explicit_exclusions(self):
        soup = recipe("soup", "계란국", "대파", "대파를 잘게 썰어 고명으로 올린다.", role="garnish")
        self.session.fridge = {
            name: (1, "개") for name in ("소금", "계란", "양파", "김치", "양배추", "콩나물", "쪽파", "실파")
        }
        with patch.object(catalog, "list_recipes", return_value=[soup]), catalog.recipe_catalog():
            data, answer = self.chat("파", "soup")
            excluded, _ = self.chat("대파", "soup", exclude=["파"])
        self.assertEqual([row["name"] for row in data["fridge_candidates"]], ["쪽파", "실파"])
        self.assertIn("고명", data["fridge_candidates"][0]["reason"])
        self.assertIn("냉장고에", answer)
        self.assertEqual(excluded["fridge_candidates"], [])
        self.assertEqual(catalog.substitution_key("쥬키니호박"), catalog.substitution_key("주키니"))

    def test_same_family_does_not_override_a_conflicting_cooking_use(self):
        dishes = [
            recipe("stock", "멸치 육수", "대파", "육수에 대파를 넣고 오래 끓인다.", role="seasoning"),
            recipe("bake", "브라운 버터 쿠키", "버터", "버터를 갈색이 될 때까지 가열해 브라운 버터를 만든다.", role="cooking_fat"),
            recipe("stew", "소고기 조림", "무", "무를 넣고 20분 끓인다.", role="main"),
        ]
        self.session.fridge = {name: (1, "개") for name in ("쪽파", "카놀라오일", "오이")}
        with patch.object(catalog, "list_recipes", return_value=dishes), catalog.recipe_catalog():
            for dish in dishes:
                with self.subTest(recipe=dish["recipe_id"]):
                    data, _ = self.chat(dish["ingredients"][0]["name"], dish["recipe_id"])
                    self.assertEqual(data["fridge_candidates"], [])

    def test_same_menu_source_needs_compatible_cooking_use(self):
        raw = recipe("raw", "계란국 변형", "대파", "대파를 잘게 썰어 고명으로 올린다.", role="garnish")
        broth = recipe("broth", "계란국 다른 버전", "대파", "대파를 넣고 육수를 오래 끓인다.",
                       substitutions=[entry("대파", "양파")], aliases=[raw["recipe_name"]])
        self.session.fridge = {"양파": (1, "개"), "실파": (1, "개")}
        with patch.object(catalog, "list_recipes", return_value=[raw, broth]), catalog.recipe_catalog():
            data, _ = self.chat("대파", "raw")
        self.assertEqual(data["alternatives"], [])
        self.assertEqual([row["name"] for row in data["fridge_candidates"]], ["실파"])

    def test_chat_uses_llm_evidence_to_fill_coarse_db_role(self):
        text = "대파를 잘게 썰어 완성한 국 위에 고명으로 올린다."
        soup = recipe("garnish", "계란국", "대파", text, role="main")
        self.session.fridge = {name: (1, "개") for name in ("양파", "참기름", "소금", "된장", "밥", "계란", "쪽파")}
        with patch.object(catalog, "list_recipes", return_value=[soup]), catalog.recipe_catalog(), \
                patch.object(agent, "classify_cooking_usage", return_value=(0, 2)) as classifier:
            baseline = catalog.resolve_substitution("garnish", "대파", fridge=self.session.fridge)
            data, _ = self.chat("대파", "garnish")
            self.chat("대파", "garnish", use_fridge=False)
        self.assertEqual(baseline["fridge_candidates"], [])
        self.assertEqual([row["name"] for row in data["fridge_candidates"]], ["쪽파"])
        self.assertEqual(data["cooking_usage"]["step_order"], 2)
        self.assertEqual(data["cooking_usage"]["evidence"], text)
        classifier.assert_called_once()
        self.assertEqual(classifier.call_args.args[-1], {2: text})

    def test_usage_extraction_cannot_override_exclusions_or_broth_rule(self):
        soup = recipe("garnish", "계란국", "대파", "대파를 고명으로 올린다.", role="main")
        broth = recipe("broth", "육수", "대파", "육수에 대파를 넣고 오래 끓인다.", role="main")
        self.session.fridge = {"쪽파": (1, "개")}
        with patch.object(catalog, "list_recipes", return_value=[soup, broth]), catalog.recipe_catalog(), \
                patch.object(agent, "classify_cooking_usage") as classifier:
            excluded, _ = self.chat("대파", "garnish", exclude=["파"])
            hot, _ = self.chat("대파", "broth")
        self.assertFalse(excluded["fridge_candidates"])
        self.assertFalse(hot["fridge_candidates"])
        classifier.assert_not_called()

    def test_usage_classifier_rejects_unknown_steps_and_api_errors(self):
        args = ("계란국", "대파", ["고명"], {2: "대파를 고명으로 올린다."})
        for content in ('{"choice":1,"step":3}', '{"choice":1,"step":2,"substitute":"재료"}', "not JSON"):
            with self.subTest(content=content):
                self.assertIsNone(classify_cooking_usage(*args, complete=lambda *_, **kw: {"content": content}))
        self.assertEqual(
            classify_cooking_usage(*args, complete=lambda *_, **kw: {"content": '{"choice":1,"step":2}'}),
            (0, 2),
        )
        self.assertIsNone(classify_cooking_usage(*args, complete=lambda *_, **kw: {"content": '{"choice":0,"step":0}'}))
        with patch("mateat.cooking_usage.completion_message", side_effect=AnswerAPIError("timeout")) as complete:
            self.assertIsNone(classify_cooking_usage(*args, complete=complete))

    def test_original_evidence_step_must_support_the_claimed_use(self):
        soup = recipe("garnish", "계란국", "대파", "대파를 고명으로 뿌려 마무리한다.", role="main")
        soup["steps"][0]["text"] = "대파를 씻어 물기를 빼 둔다."
        self.session.fridge = {"쪽파": (1, "개")}
        with patch.object(catalog, "list_recipes", return_value=[soup]), catalog.recipe_catalog(), \
                patch.object(agent, "classify_cooking_usage", return_value=(0, 1)) as classifier:
            data, _ = self.chat("대파", "garnish")
        classifier.assert_called_once()
        self.assertEqual(data["fridge_candidates"], [])
        self.assertNotIn("cooking_usage", data)

    def test_butter_flavor_in_title_or_later_step_blocks_neutral_oil(self):
        named = recipe("named", "버터 새우구이", "버터", "팬에 버터를 두르고 새우를 굽는다.", role="main")
        finished = recipe("finished", "소고기 스테이크", "버터", "팬에 버터를 두르고 소고기를 굽는다.",
                          role="cooking_fat")
        finished["steps"].append({"order": 3, "text": "불을 끈 뒤 버터를 끼얹어 풍미를 더한다."})
        self.session.fridge = {"카놀라오일": (100, "ml")}
        with patch.object(catalog, "list_recipes", return_value=[named, finished]), catalog.recipe_catalog(), \
                patch.object(agent, "classify_cooking_usage") as classifier:
            for dish in (named, finished):
                with self.subTest(dish=dish["recipe_id"]):
                    data, answer = self.chat("버터", dish["recipe_id"])
                    self.assertTrue(data["butter_flavor_required"])
                    self.assertEqual(data["fridge_candidates"], [])
                    self.assertIn("풍미", answer)
        classifier.assert_not_called()

    def test_butter_for_pan_cooking_and_other_oil_keep_their_candidates(self):
        plain = recipe("plain", "땅콩버터 소스를 곁들인 닭구이", "버터",
                       "팬에 버터를 얇게 둘러 코팅한 뒤 닭을 굽는다.", role="cooking_fat")
        oil = recipe("oil", "버터 치킨카레", "올리브오일", "팬에 올리브오일을 둘러 닭을 굽는다.", role="cooking_oil")
        self.session.fridge = {"카놀라오일": (100, "ml")}
        with patch.object(catalog, "list_recipes", return_value=[plain, oil]), catalog.recipe_catalog():
            for dish in (plain, oil):
                with self.subTest(dish=dish["recipe_id"]):
                    data, _ = self.chat(dish["ingredients"][0]["name"], dish["recipe_id"])
                    self.assertFalse(data["butter_flavor_required"])
                    self.assertEqual([row["name"] for row in data["fridge_candidates"]], ["카놀라오일"])

    def test_flavor_guard_also_filters_source_suggestions_on_the_recipe_card(self):
        dish = recipe("garlic_butter", "마늘버터 새우", "버터", "버터를 두르고 새우를 볶는다.",
                      substitutions=[entry("버터", "카놀라 오일", "기버터")], role="cooking_fat")
        self.session.fridge = {"카놀라유": (100, "ml"), "기버터": (100, "g")}
        with patch.object(catalog, "list_recipes", return_value=[dish]), catalog.recipe_catalog():
            data, _ = self.chat("버터", "garlic_butter")
            card = recipe_card("garlic_butter", self.session, use_fridge=True)
        self.assertEqual(data["substitutions"][0]["available_substitutes"], ["기버터"])
        self.assertEqual(card["ingredients"][0]["substitutes"], ["기버터"])
