import unittest
from types import SimpleNamespace
from unittest.mock import patch
from mateat.agent import search_result_rank


class FridgePriorityTests(unittest.TestCase):
    def rank(self, title, match, known=False, likes=0, dish='김치볶음밥'):
        row={'recipe_id':'r','cuisine':'한식','time_known':known}
        recipe={'recipe_name':title,'aliases':[],'engagement':{'likes':likes}}
        session=SimpleNamespace(preferences={},recipes={})
        with patch('mateat.agent.get_recipe',return_value=recipe):
            return search_result_rank(row,{'dish_name':dish,'max_minutes':30},session,match)

    def test_fridge_match_precedes_time_confirmation_and_popularity(self):
        full=self.rank('김치볶음밥',{'covered':5,'present':5,'total':5})
        half=self.rank('김치볶음밥',{'covered':2,'present':3,'total':5},known=True,likes=100000)
        self.assertGreater(full,half)

    def test_named_dish_still_precedes_other_dishes(self):
        named=self.rank('김치볶음밥',{'covered':1,'present':1,'total':5})
        other=self.rank('계란찜',{'covered':5,'present':5,'total':5},known=True)
        self.assertGreater(named,other)

    def test_quantity_coverage_precedes_presence_and_normal_mode_is_unchanged(self):
        enough=self.rank('김치볶음밥',{'covered':4,'present':4,'total':5})
        insufficient=self.rank('김치볶음밥',{'covered':3,'present':5,'total':5})
        self.assertGreater(enough,insufficient)
        self.assertGreater(self.rank('김치볶음밥',None,known=True),self.rank('김치볶음밥',None,likes=100000))

if __name__=='__main__':unittest.main()
