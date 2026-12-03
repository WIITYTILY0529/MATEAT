import unittest
from types import SimpleNamespace
from unittest.mock import patch
from mateat import catalog
from mateat.diet import DietFilter
from mateat.server import DemoHandler


class RecipeBookCardTests(unittest.TestCase):
    def test_book_keeps_saved_and_favorites_and_adds_fridge_card_data(self):
        def entry(rid,**kw):return {'recipe_id':rid,'favorite':False,'saved_at':None,'cook_count':0,**kw}
        session=SimpleNamespace(recipes={'saved':entry('saved',saved_at='2026-12-04',note='메모',rating=5),
            'star':entry('star',favorite=True),'history':entry('history',cook_count=1),
            'missing':entry('missing',favorite=True)},diet=DietFilter({}),fridge={'계란':(1,'개')})
        recipes={rid:{'recipe_id':rid,'recipe_name':rid,'ingredients':[{'name':'계란'}],
            'time':{'total_minutes':10},'cuisine':'한식'} for rid in ['saved','star','history']}
        token=catalog._catalog.set(recipes)
        try:
            with patch('mateat.server.compare_recipe_to_fridge',return_value={'present':1,'covered':0,'total':2}) as compare:
                rows=DemoHandler.book(object.__new__(DemoHandler),session)
        finally:catalog._catalog.reset(token)
        self.assertEqual([r['recipe_id'] for r in rows],['saved','star'])
        self.assertEqual(compare.call_count,2)
        self.assertEqual(rows[0]['fridge']['present'],1)
        self.assertEqual(rows[0]['note'],'메모');self.assertEqual(rows[0]['rating'],5)
        self.assertEqual(rows[1]['cook_count'],0);self.assertTrue(rows[1]['favorite'])

if __name__=='__main__':unittest.main()
