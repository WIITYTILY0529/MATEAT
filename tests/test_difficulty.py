import copy
import unittest
from unittest.mock import patch
from mateat.difficulty import normalize_difficulty
from mateat import browse
from mateat.cards import difficulty


def norm(raw=None,normalized=None,explicit=True):
    return normalize_difficulty({'difficulty':{'raw':raw,'normalized':normalized,'explicit':explicit}})

class DifficultyTests(unittest.TestCase):
    def test_missing_difficulty_has_no_visible_label(self):
        self.assertIsNone(difficulty({'difficulty': {'explicit': False}}))
        self.assertEqual(difficulty({'difficulty': {'raw':'상','explicit':True}}), '상')

    def test_equivalent_labels_and_explicit_raw_fallback(self):
        for raw,normalized in [('하','easy'),('초급','쉬움'),('난이도 : 하',None),('하(★☆☆☆☆)','easy'),('★☆☆☆☆',1),('★★☆☆☆',None),('쉬움 ★☆☆',None)]:
            self.assertEqual(norm(raw,normalized)['code'],'low',(raw,normalized))
        for raw,normalized in [('중','medium'),('보통','중급'),('중하',None),('★★☆',None),('★★★☆☆',None)]:
            self.assertEqual(norm(raw,normalized)['code'],'medium')
        for raw,normalized in [('상','hard'),('고급',None),('어려움',None),('★★★',None),('★★★★☆',None)]:
            self.assertEqual(norm(raw,normalized)['code'],'high')

    def test_ambiguous_missing_marketing_and_conflicts_stay_unknown_without_mutating_source(self):
        for data in [(None,None,False),('초간단',None,False),(None,2,True),('중 ★★☆☆☆',None,True),('하','hard',True),('대충 쉬운 편',None,True)]:
            self.assertEqual(norm(*data)['code'],'unknown',data)
        recipe={'difficulty':{'raw':'초급','normalized':'easy','explicit':True}};before=copy.deepcopy(recipe)
        self.assertEqual(normalize_difficulty(recipe)['label'],'하');self.assertEqual(recipe,before)

    def test_difficulty_filter_combines_with_cuisine_and_preserves_unknown(self):
        rows=[{'recipe_id':code,'recipe_name':code,'difficulty_info':{'code':code}} for code in ['low','medium','high','unknown']]
        facets={r['recipe_id']:{'cuisine_code':'korean','dish_type_code':'rice'} for r in rows}
        with patch.object(browse,'home_rows',return_value=rows),patch.object(browse,'browse_categories',return_value=facets),patch.object(browse,'add_time_displays',side_effect=lambda r:r):
            for code in ['low','medium','high','unknown']:
                result=browse.browse(None,{'difficulty':code,'cuisine':'korean','category':'rice'})
                self.assertEqual([r['recipe_id'] for r in result['recipes']],[code])
            self.assertEqual(browse.browse(None,{})['total'],4)

if __name__=='__main__':unittest.main()
