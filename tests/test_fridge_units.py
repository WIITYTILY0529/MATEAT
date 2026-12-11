import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mateat.cards import add_fridge_amount_details
from mateat.fridge import compare_fridge, recipe_comparison_measure


def ingredient(name, value, unit, **extra):
    return {"name": name, "amount_value": value, "amount_raw": f"{value:g}{unit}", "unit": unit, **extra}


class FridgeUnitTests(unittest.TestCase):
    def test_spoons_and_milliliters_share_one_measure(self):
        oil = ingredient("식용유", 2, "큰술")
        self.assertEqual(recipe_comparison_measure(oil, "식용유"), {"min": 30, "max": 30, "unit": "ml"})
        recipe = {"ingredients": [oil, ingredient("식용유", 1, "t")]}
        self.assertEqual(compare_fridge(recipe, {"식용유": (30, "mL")}),
                         (0, 1, 1, ["식용유 5ml 부족"], ["식용유"]))
        self.assertEqual(compare_fridge(recipe, {"식용유": (0.035, "L")})[:3], (1, 1, 1))

    def test_count_alias_is_specific_to_green_onion(self):
        recipe = {"ingredients": [ingredient("대파", 1, "대")]}
        self.assertEqual(compare_fridge(recipe, {"대파": (1, "개")})[:3], (1, 1, 1))
        self.assertEqual(recipe_comparison_measure(ingredient("갈비", 1, "대"), "갈비")["unit"], "대")

    def test_heaped_spoon_is_not_treated_as_a_level_spoon(self):
        item = {**ingredient("고추장", 1, "T"), "amount_raw": "볼록하게 1T"}
        self.assertIsNone(recipe_comparison_measure(item, "고추장"))

    def test_recommendation_refreshes_quantities_from_the_original_ingredients(self):
        item = {**ingredient("고추장", 1, "T"), "amount_raw": "볼록하게 1T"}
        row = {"recipe_id": "recipe", "fridge": {"present": 1, "total": 1, "covered": 1}}
        session = SimpleNamespace(signed_in=True, fridge={"고추장": (30, "ml")})
        with patch("mateat.cards.recipes_by_id", return_value=[{"recipe_id": "recipe", "ingredients": [item]}]):
            add_fridge_amount_details([row], session)
        self.assertEqual(row["fridge"]["covered"], 0)
        self.assertEqual(row["fridge"]["details"], ["고추장 보유 30ml · 필요 볼록하게 1T"])

    def test_unknown_conversion_shows_both_amounts_without_claiming_shortage(self):
        recipe = {"ingredients": [ingredient("두부", 300, "g"), ingredient("소금", 0.5, "tsp")]}
        result = compare_fridge(recipe, {"두부": (1, "팩"), "소금": (100, "g")})
        self.assertEqual(result, (0, 2, 2, ["두부 보유 1팩 · 필요 300g", "소금 보유 100g · 필요 0.5tsp"], []))

    def test_range_uses_upper_amount_and_optional_ingredients_do_not_consume_stock(self):
        recipe = {"ingredients": [ingredient("식용유", 1, "큰술", amount_min=1, amount_max=2),
                                  ingredient("식용유", 2, "큰술", optional=True)]}
        self.assertEqual(compare_fridge(recipe, {"식용유": (30, "ml")})[:3], (1, 1, 1))
        self.assertEqual(compare_fridge(recipe, {"식용유": (20, "ml")})[3], ["식용유 10ml 부족"])
