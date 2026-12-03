import io
import json
import unittest
from email.message import Message
from unittest.mock import Mock, patch
from mateat import catalog
from mateat.server import DemoHandler
from mateat.session import Session


class CompleteRequestTests(unittest.TestCase):
    def handler(self, payload, session):
        h=object.__new__(DemoHandler)
        h.path='/api/fridge/complete'
        body=json.dumps(payload).encode()
        h.headers=Message();h.headers['Content-Type']='application/json';h.headers['Content-Length']=str(len(body))
        h.rfile=io.BytesIO(body);h.respond=Mock();h.session=lambda:session
        return h

    def test_completion_reads_only_selected_recipe_and_records_success(self):
        session=Session();session.demo=True;session.fridge={}
        h=self.handler({'recipe_id':'one','revision':session.fridge_revision,'used':{},'save':False},session)
        recipe={'recipe_id':'one','recipe_name':'요리','ingredients':[]}
        with patch.object(catalog,'list_recipe',return_value=[recipe]) as one,patch.object(catalog,'list_recipes',side_effect=AssertionError('Full catalog must not be loaded')):
            h.do_POST()
        one.assert_called_once_with('one')
        self.assertEqual(h.respond.call_args.args[0],200)
        self.assertEqual(h.respond.call_args.args[1]['cook_count'],1)

    def test_invalid_recipe_ids_are_rejected_before_query(self):
        for payload in [None,{}, {'recipe_id':[]},{'recipe_id':''},{'recipe_id':'x'*501}]:
            h=self.handler(payload,Session())
            with patch.object(catalog,'list_recipe') as one:
                h.do_POST()
            one.assert_not_called();self.assertEqual(h.respond.call_args.args[0],400)

    def test_stock_revision_conflict_does_not_record_completion(self):
        session=Session();session.demo=True;session.fridge={}
        h=self.handler({'recipe_id':'one','revision':session.fridge_revision+1,'used':{}},session)
        recipe={'recipe_id':'one','recipe_name':'요리','ingredients':[]}
        with patch.object(catalog,'list_recipe',return_value=[recipe]):h.do_POST()
        self.assertEqual(h.respond.call_args.args[0],409)
        self.assertNotIn('one',session.recipes)

if __name__=='__main__':unittest.main()
