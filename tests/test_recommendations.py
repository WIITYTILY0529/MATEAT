import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Event
from unittest.mock import patch
from urllib.parse import parse_qs

from mateat import agent, cards, catalog, diet, recipe_store
from mateat.errors import InputError
from mateat.session import Session


def recipe(recipe_id, name, cuisine, category, minutes=20):
    return {
        "recipe_id": recipe_id,
        "recipe_name": name,
        "aliases": None,
        "recipe_summary": f"{name} 원문 소개입니다. 두 번째 문장입니다.",
        "cuisine": cuisine,
        "category": category,
        "time": {"total_minutes": minutes, "timed_steps": [{"minutes_min": 5}]},
        "ingredients": [{"name": "양파", "normalized_name": "양파"}],
        "steps": [{"order": 1, "text": "양파를 썰어요."}],
    }


def model_search(*queries, name="search_recipes"):
    return {"tool_calls": [
        {"id": f"search-{index}", "type": "function",
         "function": {"name": name, "arguments": json.dumps(args)}}
        for index, args in enumerate(queries)
    ]}


def ids(rows):
    return [row["recipe_id"] for row in rows]


class RecommendationTest(unittest.TestCase):
    def setUp(self):
        rows = [
            recipe("kimchi", "김치찌개", "한식", "찌개"),
            recipe("pork-kimchi", "돼지고기 김치찌개", "한식", "찌개"),
            recipe("bulgogi", "소불고기", "한식", "구이"),
            recipe("salad", "그린 샐러드", "양식", "샐러드", None),
            recipe("soup", "토마토 수프", "양식", "국"),
            recipe("tart", "과일타르트", "양식", "디저트"),
        ]
        self.session = Session()
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(agent, "api_config"))
        stack.enter_context(patch.object(agent.random, "shuffle"))
        self.citation_query = stack.enter_context(patch.object(recipe_store, "query", return_value=[]))
        stack.enter_context(patch.object(catalog, "list_recipes", return_value=rows))
        stack.enter_context(catalog.recipe_catalog())

    def chat(self, request, *messages, **kwargs):
        with patch.object(agent, "completion_message", side_effect=messages) as completion:
            result = agent.chat_result({"request": request, **kwargs}, self.session)
        self.assertEqual(completion.call_count, len(messages))
        return result

    def test_home_reads_compact_table_and_uses_originals_only_when_table_is_missing(self):
        compact = {"recipe_name": "김치찌개", "ingredients": []}
        expected = [{"recipe_id": "kimchi", **compact}]
        with patch.object(recipe_store, "fetch_pages", return_value=[{"recipe_id": "kimchi", "recipe": compact}]) as query:
            self.assertEqual(recipe_store.fetch_home_recipes(), expected)
            query.assert_called_once_with("home_recommendation_recipes", "recipe_id,recipe", "recipe_id", page_size=1000)
        with patch.object(recipe_store, "fetch_pages", side_effect=[recipe_store.RecipeTableUnavailable(), expected]) as query:
            self.assertEqual(recipe_store.fetch_home_recipes(), expected)
            self.assertEqual(query.call_args.args, ("recipes", recipe_store.HOME_SELECT, "recipe_id"))

    def test_home_paginates_all_recipes_even_with_a_lower_api_row_cap(self):
        data = [{"recipe_id": f"{i:05}", "recipe": {}} for i in range(5624)]
        for cap, expected_requests in [(1000, 7), (500, 13)]:
            def page(table, params):
                query = parse_qs(params)
                self.assertEqual(table, "home_recommendation_recipes")
                self.assertEqual(query["limit"], ["1000"])
                after = query.get("recipe_id", ["gt.-1"])[0]
                start = int(after.removeprefix("gt.")) + 1
                return data[start:start + cap]

            with self.subTest(api_cap=cap), patch.object(recipe_store, "query", side_effect=page) as query:
                self.assertEqual(ids(recipe_store.fetch_home_recipes()), ids(data))
                self.assertEqual(query.call_count, expected_requests)

    def test_home_cache_shares_one_initial_read_across_requests(self):
        cache = recipe_store.HomeRecipeCache()
        reading, finish = Event(), Event()

        def fetch():
            reading.set()
            self.assertTrue(finish.wait(3))
            return [{"recipe_id": "first"}]

        with patch.object(recipe_store, "fetch_home_recipes", side_effect=fetch) as fetch, ThreadPoolExecutor(3) as pool:
            try:
                requests = [pool.submit(cache.read) for _ in range(3)]
                self.assertTrue(reading.wait(3))
                self.assertTrue(all(not request.done() for request in requests))
            finally:
                finish.set()
            self.assertEqual([ids(request.result(3)) for request in requests], [["first"]] * 3)
            fetch.assert_called_once()

    def test_home_cache_returns_stale_while_one_refresh_loads_new_rows(self):
        cache = recipe_store.HomeRecipeCache()
        old, new = [{"recipe_id": "old"}], [{"recipe_id": "new"}]
        finish = Event()

        def refresh():
            self.assertTrue(finish.wait(3))
            return new

        with patch.object(recipe_store.time, "monotonic", return_value=0) as clock, \
                patch.object(recipe_store, "fetch_home_recipes", return_value=old):
            self.assertEqual(cache.read(), old)
            clock.return_value = 61
            with patch.object(recipe_store, "fetch_home_recipes", side_effect=refresh) as fetch:
                try:
                    self.assertEqual([cache.read() for _ in range(8)], [old] * 8)
                    pending = cache.pending
                finally:
                    finish.set()
                self.assertEqual(pending.result(3), new)
                fetch.assert_called_once()
            self.assertEqual(cache.read(), new)

    def test_home_cache_retries_a_failed_refresh_and_bounds_stale_data(self):
        cache = recipe_store.HomeRecipeCache()
        old = [{"recipe_id": "old"}]
        finish = Event()

        def fail():
            self.assertTrue(finish.wait(3))
            raise recipe_store.RecipeStoreError("offline")

        with patch.object(recipe_store.time, "monotonic", return_value=0) as clock, \
                patch.object(recipe_store, "fetch_home_recipes", return_value=old):
            self.assertEqual(cache.read(), old)
            clock.return_value = 61
            with patch.object(recipe_store, "fetch_home_recipes", side_effect=fail) as fetch, \
                    patch.object(recipe_store.log, "warning"):
                try:
                    self.assertEqual(cache.read(), old)
                    pending = cache.pending
                finally:
                    finish.set()
                with self.assertRaises(recipe_store.RecipeStoreError):
                    pending.result(3)
                self.assertEqual(cache.read(), old)
                fetch.assert_called_once()
                clock.return_value = 300
                with self.assertRaises(recipe_store.RecipeStoreError):
                    cache.read()
                self.assertEqual(fetch.call_count, 2)

    def test_open_recommendation_caps_results_and_keeps_cards_in_answer_order(self):
        self.session.preferences = {"한식": 5}
        result = self.chat("저녁 메뉴 추천해줘", model_search({}, {"dish_name": "저녁"}))

        self.assertEqual(result["status"], "results_only")
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(ids(result["results"][0][2]), ["kimchi", "bulgogi", "salad"])
        self.assertEqual(ids(result["cards"]), ids(result["candidates"]))
        self.assertEqual(ids(result["cards"]), ids(self.session.candidates["main"]))
        self.assertFalse(any(card["open"] for card in result["cards"]))
        positions = [result["answer"].index(f"**{card['recipe_name']}**") for card in result["cards"]]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("**김치찌개** · 20분 — 따뜻한 국물이 당길 때", result["answer"])
        self.assertIn("**소불고기** · 20분 — 밥과 함께 든든하게 먹고 싶을 때", result["answer"])
        self.assertIn("**그린 샐러드** · 조리 시간 미확인 — 가볍게 먹고 싶을 때", result["answer"])
        self.assertNotIn("원문 소개입니다.", result["answer"])
        self.assertIn("원문 소개입니다.", result["cards"][0]["recipe_summary"])
        tool_messages = [message for message in self.session.history("main") if message["role"] == "tool"]
        self.assertEqual([message["tool_call_id"] for message in tool_messages], ["search-0", "search-1"])

    def test_short_cooking_time_and_missing_category_have_recommendation_reasons(self):
        rows = [recipe("rice", "명란 비빔밥", "한식", "비빔밥/한그릇", 5),
                recipe("other", "특선 요리", None, None, None)]
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            result = self.chat("메뉴 추천해줘", model_search({}))

        self.assertIn("**명란 비빔밥** · 5분 — 조리 시간이 짧은 메뉴를 고르고 싶을 때", result["answer"])
        self.assertIn("**특선 요리** · 조리 시간 미확인 — 오늘 메뉴에 변화를 주고 싶을 때", result["answer"])

    def test_follow_up_uses_other_candidates(self):
        first = self.chat("메뉴 추천해줘", model_search({}))
        second = self.chat("다른 메뉴 보여줘", model_search({}))

        self.assertEqual(len(second["cards"]), 3)
        self.assertFalse(set(ids(first["cards"])) & set(ids(second["cards"])))
        self.assertNotIn("pork-kimchi", ids(first["cards"]))

    def test_category_matches_category_and_named_search_matches_title_or_alias(self):
        noodle = recipe("noodle", "잔치국수", "한식", "면요리")
        noodle["aliases"] = ["온국수"]
        rows = [recipe("soup", "호박잎 된장국", "한식", "국/찌개"),
                recipe("broth", "코인육수 어묵탕", "한식", "국/탕"),
                recipe("stew", "김치찌개", "한식", "찌개"),
                noodle, recipe("dumpling", "중국식 만두", "중식", "만두")]
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            self.assertEqual(ids(catalog.search_recipes(dish_name="국")), ["soup", "broth"])
            self.assertEqual(ids(catalog.search_recipes(dish_name="국 요리 추천해줘")), ["soup", "broth"])
            self.assertEqual(ids(catalog.search_recipes(dish_name="국물")), ["soup", "broth", "stew"])
            for name in ("잔치국수", "온국수"):
                self.assertEqual(ids(catalog.search_recipes(dish_name=name)), ["noodle"])

    def test_ingredient_family_excludes_raw_or_normalized_names(self):
        rows = []
        for ingredient_id, original, normalized in [
            ("onion", "양파", "양파"), ("leek", "대파", "대파"),
            ("scallion", "쪽파", "쪽파"), ("powder", "양파 가루", "분말 양념"),
            ("paprika", "파프리카", "파프리카"), ("soy", "간장소스", "양념"),
            ("chili", "고춧가루", "고춧가루"), ("flour", "박력분", "박력분"),
            ("rice", "찹쌀가루", "찹쌀가루"),
        ]:
            row = recipe(ingredient_id, ingredient_id, "한식", "볶음")
            row["ingredients"] = [{"name": original, "normalized_name": normalized}]
            rows.append(row)
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            for family, removed in (("파", {"onion", "leek", "scallion", "powder"}),
                                    ("양파", {"onion"}), ("간장", {"soy"}),
                                    ("고추", {"chili"}), ("밀가루", {"flour"})):
                with self.subTest(family=family):
                    found = catalog.search_recipes(exclude_ingredients=[family])
                    self.assertEqual(set(ids(rows)) - set(ids(found)), removed)
            self.assertEqual(ids(catalog.search_recipes(include_ingredients=["양파"])), ["onion"])
            self.assertEqual(catalog.search_recipes(include_ingredients=["파"]), [])

    def test_warm_recommendation_uses_broth_categories_and_caps_cards(self):
        rows = [recipe("noodle", "잔치국수", "한식", "면요리"),
                recipe("dumpling", "중국식 만두", "중식", "만두"),
                recipe("stew", "김치찌개", "한식", "찌개"),
                recipe("soup", "호박잎 된장국", "한식", "국/찌개"),
                recipe("broth", "코인육수 어묵탕", "한식", "국/탕"),
                recipe("miso", "미소된장국", "일식", "국/탕")]
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            for queries in (({},), ({"dish_name": "국"},), ({"dish_name": "국물"},), ({}, {"dish_name": "국"})):
                with self.subTest(queries=queries):
                    result = self.chat("밖이 춥네. 따뜻한 요리 추천해줘.", model_search(*queries))
                    self.assertEqual(len(result["results"]), 1)
                    self.assertEqual(result["results"][0][1]["dish_name"], "국물")
                    self.assertEqual(len(result["cards"]), 3)
                    self.assertEqual(ids(result["cards"]), ids(result["results"][0][2]))
                    self.assertTrue(set(ids(result["cards"])) <= {"stew", "soup", "broth", "miso"})
                    self.assertTrue(result["answer"].startswith("따뜻한 국물 요리로 골라봤어요."))
            exact = self.chat("따뜻한 요리로 잔치국수 추천해줘", model_search({"dish_name": "잔치국수"}))
            self.assertEqual(ids(exact["cards"]), ["noodle"])

            category = self.chat("국물 요리 추천해줘", model_search({"dish_name": "국물"}))
            self.assertEqual(len(category["cards"]), 3)
            filtered = self.chat("양파가 들어간 따뜻한 요리 추천해줘",
                                 model_search({"dish_name": "국", "include_ingredients": ["양파"]}))
            self.assertEqual(filtered["results"][0][1]["include_ingredients"], ["양파"])
            self.assertEqual(len(filtered["cards"]), 3)
            listed = self.chat("국물 요리 목록 보여줘", model_search({"dish_name": "국물"}))
            self.assertEqual(len(listed["cards"]), 4)

    def test_follow_up_with_an_active_filter_keeps_search_behavior(self):
        args = {"include_ingredients": ["양파"]}
        self.chat("양파 들어간 음식 보여줘", model_search(args))
        result = self.chat("다른 메뉴 보여줘", model_search(args))

        self.assertEqual(len(result["cards"]), 5)
        self.assertEqual(result["search_page"]["total"], 6)
        self.assertFalse(any(card["open"] for card in result["cards"]))
        self.assertEqual(result["results"][0][1]["include_ingredients"], ["양파"])

    def test_other_search_flows_keep_their_cards(self):
        for args, kwargs, count in [
            ({"dish_name": "김치찌개"}, {}, 2),
            ({"include_ingredients": ["양파"]}, {}, 5),
            ({}, {"use_fridge": True}, 5),
        ]:
            with self.subTest(args=args, kwargs=kwargs):
                result = self.chat("요리 추천해줘", model_search(args), **kwargs)
                self.assertEqual(len(result["cards"]), count)
                self.assertFalse(any(card["open"] for card in result["cards"]))
                self.assertEqual(result["answer"], "")

        fridge = self.chat("냉장고 재료로 요리 추천해줘", model_search({}, name="find_recipes_by_fridge"),
                           {"content": "냉장고에서 만들 수 있는 메뉴입니다."})
        self.assertEqual(len(fridge["cards"]), 5)
        self.assertFalse(any(card["open"] for card in fridge["cards"]))

        cooking = self.chat("조리하면서 다른 메뉴도 추천해줘", model_search({}), {"content": "다른 메뉴입니다."},
                            recipe_id="kimchi")
        self.assertEqual(len(cooking["cards"]), 5)
        self.assertNotIn("kimchi", ids(cooking["cards"]))

    def test_search_ranks_all_candidates_before_paging_and_more_needs_no_model(self):
        rows = [recipe(f"r{i}", f"묵은지 김치찌개 {i}", "한식", "찌개") for i in range(11)]
        exact = recipe("exact", "김치찌개", "기타", "찌개")
        popular = recipe("popular", "돼지고기 김치찌개", "한식", "찌개")
        popular["engagement"] = {"likes": 10, "comments": 5}
        popular_tie = recipe("popular-tie", "참치 김치찌개", "한식", "찌개")
        popular_tie["engagement"] = {"likes": 10, "comments": 1}
        rows.extend([popular_tie, popular, exact])
        self.session.preferences = {"한식": 5}
        self.citation_query.return_value = [
            {"recipe_id": "exact", "ai_briefing_citation_count": 0},
            {"recipe_id": "popular", "ai_briefing_citation_count": 15350020},
        ]
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            result = self.chat("김치찌개 찾아줘", model_search({"dish_name": "김치찌개"}))
            page = result["search_page"]
            self.assertEqual((page["shown"], page["total"]), (5, 14))
            self.assertEqual(ids(result["cards"])[:3], ["exact", "popular", "popular-tie"])
            with patch.object(agent, "completion_message", side_effect=AssertionError("unexpected model call")):
                next_page = agent.more_search_results({"id": page["id"], "offset": 5}, self.session)
                last_page = agent.more_search_results({"id": page["id"], "offset": 10}, self.session)
        all_ids = ids(result["cards"] + next_page["cards"] + last_page["cards"])
        self.assertEqual(len(all_ids), 14)
        self.assertEqual(set(all_ids), set(ids(rows)))
        for call, page_cards in zip(self.citation_query.call_args_list,
                                    [result["cards"], next_page["cards"], last_page["cards"]], strict=True):
            view, params = call.args
            self.assertEqual(view, "recipe_blogger_citations")
            self.assertEqual(parse_qs(params)["recipe_id"], [f'in.({",".join(map(json.dumps, sorted(ids(page_cards))))})'])
            self.assertTrue(all("search_metrics" in card for card in page_cards))
        self.assertEqual([card["search_metrics"]["blogger_ai_citations"] for card in result["cards"][:3]],
                         [0, 15350020, None])

    def test_unavailable_citations_leave_search_cards_and_sample_values_intact(self):
        args = {"dish_name": "김치찌개"}
        initial = self.chat("김치찌개 찾아줘", model_search(args))["cards"]
        self.citation_query.side_effect = recipe_store.RecipeTableUnavailable()
        with self.assertLogs("mateat", level="WARNING"):
            unavailable = self.chat("김치찌개 찾아줘", model_search(args))["cards"]
        self.assertEqual(unavailable, initial)
        self.assertEqual(len(unavailable), 2)

    def test_fridge_coverage_or_preference_outranks_popularity(self):
        self.session.fridge = {"양파": (1, "개")}
        preferred = recipe("preferred", "양파 비빔밥", "한식", "비빔밥/한그릇")
        preferred["ingredients"] = [
            {"name": "양파", "normalized_name": "양파", "amount_value": 1, "unit": "개"},
            {"name": "당근", "normalized_name": "당근", "amount_value": 1, "unit": "개"},
        ]
        ready = recipe("ready", "양파 수프", "양식", "국/탕")
        ready["ingredients"] = preferred["ingredients"][:1]
        ready["engagement"] = {"likes": 1, "comments": 0}
        popular = recipe("popular", "양파 샐러드", "양식", "샐러드")
        popular["ingredients"] = preferred["ingredients"]
        popular["engagement"] = {"likes": 1000, "comments": 20}
        self.session.preferences = {"한식": 5}
        args = {"include_ingredients": ["양파"]}
        with patch.object(catalog, "list_recipes", return_value=[popular, preferred, ready]), catalog.recipe_catalog():
            off = self.chat("양파 요리 찾아줘", model_search(args))
            on = self.chat("양파 요리 찾아줘", model_search(args), use_fridge=True)
        self.assertEqual(off["cards"][0]["recipe_id"], "preferred")
        self.assertEqual(on["cards"][0]["recipe_id"], "ready")

    def test_multiple_tool_searches_share_one_page_and_unique_total(self):
        rows = [recipe(f"r{i}", f"양파 요리 {i}", "한식", "볶음") for i in range(7)]
        rows.extend(recipe(f"b{i}", f"두부 요리 {i}", "한식", "볶음") for i in range(7))
        for row in rows[6:]:
            row["ingredients"].append({"name": "두부", "normalized_name": "두부"})
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            result = self.chat("양파나 두부 요리 찾아줘", model_search({"include_ingredients": ["양파"]},
                                                                     {"include_ingredients": ["두부"]}),
                               {"content": "검색 결과를 보여 드려요."})
        self.assertEqual(len(result["cards"]), 5)
        self.assertEqual(result["search_page"]["total"], 14)

    def test_chat_catalog_reads_matching_alias_rows_and_only_visible_originals(self):
        matching = recipe("one", "잔치국수", "한식", "면요리")
        matching["aliases"] = ["온 국수"]
        other = recipe("two", "된장찌개", "한식", "찌개")
        excluded = recipe("three", "계란 온국수", "한식", "면요리")
        excluded["ingredients"] = [{"name": "계란", "normalized_name": "계란"}]
        titles = [{key: row[key] for key in ("recipe_id", "recipe_name", "aliases", "category")}
                  for row in (matching, other, excluded)]
        summaries_only = [{key: value for key, value in row.items() if key != "steps"}
                          for row in (matching, excluded)]
        self.session.user_profile["allergy"] = ["계란"]
        tags = {"양파": (set(), set()), "계란": ({"egg"}, set())}
        with patch.object(catalog, "list_recipe_titles", return_value=titles), \
                patch.object(diet, "load_tags", return_value=tags), \
                patch.object(catalog, "list_chat_summaries", return_value=summaries_only) as summaries, \
                patch.object(catalog, "list_recipe_records", return_value=[matching]) as originals, \
                catalog.recipe_catalog(chat=True):
            result = self.chat("온국수 찾아줘", model_search({"dish_name": "온국수"}))
        summaries.assert_called_once_with(["one", "three"])
        originals.assert_called_once_with(["one"])
        self.assertEqual(ids(result["cards"]), ["one"])
        self.assertEqual(result["cards"][0]["steps"][0]["text"], "양파를 썰어요.")

    def test_allergy_exclusions_apply_to_chat_fridge_and_home(self):
        rows = []
        for recipe_id, name, normalized, ingredient, product in [
            ("safe", "양파 요리", "양파", "양파", None),
            ("egg", "달걀 요리", "달걀", "달걀", None),
            ("possible", "어묵 요리", "두부", "어묵", None),
            ("unknown", "특제 요리", "특제 소스", "특제 소스", None),
            ("shrimp", "새우젓 요리", "새우젓", "새우젓", None),
            ("product", "양파 소스 요리", "양파", "양파", "달걀"),
        ]:
            row = recipe(recipe_id, name, "한식", "볶음")
            row["ingredients"] = [{"name": ingredient, "normalized_name": normalized, "product_name": product,
                                   "amount_value": 1, "unit": "개", "optional": recipe_id == "egg"}]
            rows.append(row)
        self.session.user_profile["allergy"] = ["계란", "새우"]
        tags = {"계란": ({"egg"}, set()), "어묵": (set(), {"egg"}), "두부": (set(), set()),
                "양파": (set(), set()), "새우젓": ({"seafood"}, set())}
        with patch.object(diet, "load_tags", return_value=tags), \
                patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            result = self.chat("아무 요리 추천해줘", model_search({}))
            self.assertEqual(ids(result["cards"]), ["safe"])
            self.assertEqual(set(result["results"][0][1]["exclude_ingredients"]), {"계란", "어묵", "새우"})
            self.assertEqual(self.session.exclusions["main"], set())
            self.assertEqual(ids(cards.home(self.session)), ["safe"])
            fridge = self.chat("냉장고 재료로 추천해줘", model_search(
                {"exclude_ingredients": ["대파"]}, name="find_recipes_by_fridge"),
                {"content": "달걀 요리를 추천해요."})
            self.assertEqual(ids(fridge["cards"]), ["safe"])
            self.assertEqual(set(fridge["results"][0][1]["exclude_ingredients"]), {"계란", "어묵", "새우", "대파"})
            self.assertNotIn("달걀 요리", fridge["answer"])

    def test_missing_allergen_tags_cannot_return_unchecked_recommendations(self):
        self.session.user_profile["allergy"] = ["유제품"]
        with patch.object(diet, "load_tags", return_value={}):
            result = self.chat("아무거나 추천해줘", model_search({}), {"content": "카페라떼를 추천해요."})
            self.assertEqual(result["cards"], [])
            self.assertEqual(result["answer"], agent.ALLERGY_NO_RESULTS)
            self.assertEqual(result["results"][0][1]["exclude_ingredients"], ["유제품"])
            self.assertEqual(cards.home(self.session), [])
            result = self.chat("아무거나 추천해줘", {"content": "카페라떼를 추천해요."})
            self.assertEqual(result["answer"], agent.ALLERGY_NO_RESULTS)

    def test_allergy_exclusions_apply_to_substitutes_and_their_answer(self):
        row = recipe("onion", "양파 볶음", "한식", "볶음")
        row["substitutions"] = [{"original_ingredient": "양파", "substitutes": ["버터", "특제 소스", "대파"]}]
        self.session.user_profile["allergy"] = ["유제품"]
        tags = {"양파": (set(), set()), "대파": (set(), set()), "버터": ({"dairy"}, set())}
        with patch.object(diet, "load_tags", return_value=tags), \
                patch.object(catalog, "list_recipes", return_value=[row]), catalog.recipe_catalog():
            result = self.chat("양파 대신 뭐 써?", model_search(
                {"recipe_id": "onion", "ingredient": "양파"}, name="lookup_substitution"),
                {"content": "버터를 써도 돼요."})
        self.assertEqual(result["results"][0][2]["substitutions"][0]["substitutes"], ["대파"])
        self.assertIn("대파", result["answer"])
        self.assertNotIn("버터", result["answer"])

    def test_allergy_warning_is_kept_for_explicit_recipe_details_only(self):
        self.session.user_profile["allergy"] = ["양파"]
        details = model_search({"recipe_id": "kimchi"}, name="get_recipe_details")
        direct = self.chat("김치찌개 만드는 법 알려줘", details, {"content": "조리 카드로 보여 드릴게요."})
        self.assertEqual(direct["cards"][0]["diet"]["status"], "blocked")
        recommended = self.chat("김치찌개 추천해줘", details, {"content": "김치찌개를 추천해요."})
        self.assertEqual(recommended["cards"], [])
        self.assertEqual(recommended["answer"], agent.ALLERGY_NO_RESULTS)

    def test_search_continuation_rechecks_updated_recipes_for_allergies(self):
        rows = [recipe(str(i), f"양파 요리 {i}", "한식", "볶음") for i in range(6)]
        self.session.user_profile["allergy"] = ["양파가루"]
        with patch.object(catalog, "list_recipes", return_value=rows), catalog.recipe_catalog():
            result = self.chat("양파 요리 찾아줘", model_search({"include_ingredients": ["양파"]}))
            rows[-1]["ingredients"].append({"name": "양파 가루", "normalized_name": "양파가루"})
            with self.assertRaisesRegex(InputError, "레시피 목록이 바뀌었어요"):
                agent.more_search_results({"id": result["search_page"]["id"], "offset": 5}, self.session)


if __name__ == "__main__":
    unittest.main()
