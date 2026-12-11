import copy
import unittest
from unittest.mock import patch
from mateat import browse as module
from mateat.errors import InputError


def row(rid,known=False,minutes=None,present=0):
    return {'recipe_id':rid,'recipe_name':rid,'time':{'time_known':known,'minutes':minutes},'fridge':{'present':present,'total':5}}

class BrowseTests(unittest.TestCase):
    def test_ingredient_filter_uses_the_actual_ingredients(self):
        rows = [{**row("title"), "recipe_name": "두부 스테이크", "art": ["감자"]},
                {**row("ingredient"), "recipe_name": "매콤 볶음", "art": ["두부"]}]
        with patch.object(module, "home_rows", return_value=rows), patch.object(module, "browse_categories", return_value={}), \
                patch.object(module, "add_time_displays", side_effect=lambda r:r):
            result = module.browse(None, {"ingredient": "두부"})
        self.assertEqual([r["recipe_id"] for r in result["recipes"]], ["ingredient"])

    def test_filters_all_recipes_not_just_the_first_home_page(self):
        rows=[row('rice'+str(n)) for n in range(35)]+[row('last-noodle')]
        facets={r['recipe_id']:{'dish_type_code':'rice','cuisine_code':'korean'} for r in rows};facets['last-noodle']['dish_type_code']='noodles'
        with patch.object(module,'home_rows',return_value=rows),patch.object(module,'browse_categories',return_value=facets),patch.object(module,'add_time_displays',side_effect=lambda r:r):
            result=module.browse(None,{'category':'noodles','cuisine':'korean'})
        self.assertEqual(result['total'],1);self.assertEqual(result['recipes'][0]['recipe_id'],'last-noodle')

    def test_time_filter_uses_confirmed_total_or_estimated_upper_bound_and_does_not_sum_waits(self):
        rows=[row('source',True,15),row('estimate'),row('too-slow'),row('missing')]
        facets={'estimate':{'estimated_cooking_max':30},'too-slow':{'estimated_cooking_min':10,'estimated_cooking_max':40}}
        with patch.object(module,'home_rows',return_value=rows),patch.object(module,'browse_categories',return_value=facets),patch.object(module,'add_time_displays',side_effect=lambda r:r):
            result=module.browse(None,{'minutes':'30'})
        self.assertEqual([r['recipe_id'] for r in result['recipes']],['source','estimate'])

    def test_pagination_and_fridge_priority_keep_stable_recipe_order(self):
        rows=[row('r'+str(n),present=n%5) for n in range(30)]
        with patch.object(module,'home_rows',return_value=rows) as ranking,patch.object(module,'browse_categories',return_value={}),patch.object(module,'add_time_displays',side_effect=lambda r:r):
            first=module.browse(None,{'fridge':'1'});second=module.browse(None,{'fridge':'1','offset':'24'})
        self.assertEqual(first['total'],30);self.assertEqual(len(first['recipes']),24);self.assertTrue(first['has_more']);self.assertFalse(second['has_more'])
        ranking.assert_called_with(None,fridge_weight=4,fridge_coverage_offset=0.5)
        self.assertEqual(first['recipes'][0]['recipe_id'],'r0')  # Keep weighted preference order, not raw fridge ratio.
        self.assertEqual(len({r['recipe_id'] for r in first['recipes']+second['recipes']}),30)

    def test_invalid_filters_rejected_before_database_queries(self):
        for data in [{'category':'injected'},{'cuisine':'wrong'},{'minutes':'-1'},{'offset':'-1'},{'q':'x'*81},{'fridge':'true'}]:
            with self.assertRaises(InputError):module.browse(None,data)

    def test_english_titles_only_load_for_current_page_and_matching_source_titles(self):
        rows = [row('r'+str(n)) for n in range(30)]
        translations = [
            {'recipe_id': 'r24', 'source_title': 'r24', 'english_title': 'New title'},
            {'recipe_id': 'r25', 'source_title': 'old', 'english_title': 'Stale title'},
        ]
        with patch.object(module, 'home_rows', return_value=rows), patch.object(module, 'browse_categories', return_value={}), \
                patch.object(module, 'add_time_displays', side_effect=lambda r: r), patch.object(module, 'query', return_value=translations) as query:
            korean = module.browse(None, {'offset': '24'})
            query.assert_not_called()
            self.assertNotIn('english_title', korean['recipes'][0])
            english = module.browse(None, {'offset': '24', 'language': 'en'})
        self.assertEqual(english['recipes'][0]['english_title'], 'New title')
        self.assertIsNone(english['recipes'][1]['english_title'])
        self.assertIn('r24', query.call_args.args[1])
        self.assertNotIn('r23', query.call_args.args[1])

if __name__=='__main__':unittest.main()
