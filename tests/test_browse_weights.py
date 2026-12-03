import unittest
from types import SimpleNamespace
from unittest.mock import patch
from mateat import cards
from mateat.diet import DietFilter


def recipe(rid, title, cuisine='한식', ingredients=('쌀',), likes=0):
    return {'recipe_id':rid,'recipe_name':title,'cuisine':cuisine,'category':'밥',
            'ingredients':[{'name':name} for name in ingredients],
            'time':{'total_minutes':None},'engagement':{'likes':likes}}


class BrowseWeightTests(unittest.TestCase):
    def ranked(self, recipes, shares, *, on, disliked=(), preferences=None, allergy=(), preferred=('선호요리',)):
        session=SimpleNamespace(user_profile={'time':'상관없음'},
            profile={'preferred_foods':list(preferred),'disliked_ingredients':list(disliked)},
            preferences=preferences or {},favorites=set(),fridge={},signed_in=True,
            diet=DietFilter({'allergy':list(allergy)}))
        token=cards._catalog.set({r['recipe_id']:r for r in recipes})
        try:
            with patch.object(cards,'compare_recipe_to_fridge',side_effect=lambda rid,**kw: {'present':shares[rid],'total':4}):
                return [r['recipe_id'] for r in cards.home_rows(session,prefer_fridge=on)]
        finally:
            cards._catalog.reset(token)

    def test_custom_preference_matches_recipe_name_or_category(self):
        rows=[recipe('popular','다른요리',likes=100),recipe('pasta','토마토 파스타')]
        self.assertEqual(self.ranked(rows,{'popular':0,'pasta':0},on=False,preferred=['파스타']),['pasta','popular'])
        rows[1]['category']='면'
        self.assertEqual(self.ranked(rows,{'popular':0,'pasta':0},on=False,preferred=['면']),['pasta','popular'])
        self.assertEqual(self.ranked(rows,{'popular':0,'pasta':0},on=False,preferred=['든든한 요리']),['popular','pasta'])

    def test_on_boosts_fridge_weight_while_off_keeps_existing_weight(self):
        rows=[recipe('liked','선호요리'),recipe('stock','다른요리')]
        self.assertEqual(self.ranked(rows,{'liked':0,'stock':3},on=False),['liked','stock'])
        self.assertEqual(self.ranked(rows,{'liked':0,'stock':3},on=True),['stock','liked'])

    def test_preferences_can_outweigh_full_fridge_coverage(self):
        rows=[recipe('liked','선호요리'),recipe('disliked','다른요리','양식',['오이'],likes=100000)]
        self.assertEqual(self.ranked(rows,{'liked':2,'disliked':4},on=True,disliked=['오이'],preferences={'한식':5,'양식':1}),['liked','disliked'])

    def test_allergy_exclusion_and_popularity_tie_break_remain(self):
        rows=[recipe('low','A',likes=1),recipe('high','B',likes=100),recipe('blocked','C',ingredients=['오이'],likes=100000)]
        self.assertEqual(self.ranked(rows,{'low':2,'high':2,'blocked':4},on=True,allergy=['오이']),['high','low'])

if __name__=='__main__':unittest.main()
