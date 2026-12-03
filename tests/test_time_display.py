import copy
import unittest
from unittest.mock import patch

from mateat import cards, catalog, recipe_store


class TimeDisplayTest(unittest.TestCase):
    def test_display_metadata_does_not_change_original_time_or_filter(self):
        recipe = {'recipe_id': 'r', 'time': {'total_minutes': None, 'timed_steps': [{'minutes_min': 5}]}}
        original = copy.deepcopy(recipe)
        row = {'recipe_id': 'r', 'time': catalog.recipe_time(recipe)}
        estimate = {'status': 'estimated', 'cooking_minutes_min': 30, 'cooking_minutes_max': 45,
                    'waiting_details': [{'label': '뜸', 'minutes_min': 5, 'minutes_max': 5}]}
        with patch.object(cards, 'recipe_time_displays', return_value={'r': estimate}):
            self.assertIs(cards.add_time_displays([row])[0]['time_estimate'], estimate)
        self.assertEqual(recipe, original)
        self.assertEqual(row['time'], {'raw': None, 'minutes': 5, 'time_known': False})
        self.assertEqual(catalog.recipe_minutes(recipe), (5, False))

    def test_confirmed_time_is_never_replaced_and_invalid_or_unavailable_estimates_are_ignored(self):
        known = {'recipe_id': 'known', 'time': {'minutes': 20, 'time_known': True}}
        with patch.object(cards, 'recipe_time_displays') as lookup:
            cards.add_time_displays([known])
            lookup.assert_not_called()
        unknown = {'recipe_id': 'r', 'time': {'minutes': None, 'time_known': False}}
        for estimate in [{'status': 'insufficient'}, {'status': 'estimated', 'cooking_minutes_min': 30, 'cooking_minutes_max': 10}, {'status': 'estimated', 'cooking_minutes_min': True, 'cooking_minutes_max': 10}]:
            with patch.object(cards, 'recipe_time_displays', return_value={'r': estimate}):
                self.assertNotIn('time_estimate', cards.add_time_displays([dict(unknown)])[0])
        with patch.object(cards, 'recipe_time_displays', side_effect=recipe_store.RecipeStoreError()):
            self.assertNotIn('time_estimate', cards.add_time_displays([unknown])[0])

    def test_projection_is_cached_and_requests_only_display_fields(self):
        rows = [{'recipe_id': 'r', 'estimate': {'status': 'estimated'}}, {'recipe_id': 'other', 'estimate': {}}]
        recipe_store.time_display_batch.cache_clear()
        with patch.object(recipe_store, 'query', return_value=rows) as query:
            self.assertEqual(recipe_store.recipe_time_displays(['r']), {'r': {'status': 'estimated'}})
        self.assertEqual(query.call_args.args[0], 'recipe_time_display')
        self.assertIn('recipe_id=in.', query.call_args.args[1])
        self.assertIn('select=recipe_id,estimate', query.call_args.args[1])
