import tempfile,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
from local_author_six import open_db,research,copied_phrase
class ResearchInputs(unittest.TestCase):
    def test_cache_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open_db(Path(tmp)/'test.sqlite') as d,patch('local_author_six.time.sleep'),patch('local_author_six.api',side_effect=[
                {'entities':{'Q42':{'sitelinks':{'enwiki':{'title':'Topic'}}}}},
                {'query':{'pages':[{'pageprops':{'wikibase_item':'Q42'},'extract':'Example reference material.','fullurl':'https://en.wikipedia.org/wiki/Topic','lastrevid':123}]}}
            ]) as api:
                first=research(d,'Q42','hash')
                self.assertEqual(first,('https://en.wikipedia.org/wiki/Topic',123,'Example reference material.'))
                self.assertEqual(research(d,'Q42','hash'),first)
                self.assertEqual(api.call_count,2)
    def test_copy_check(self):
        text='one two three four five six seven eight nine ten eleven twelve thirteen'
        self.assertTrue(copied_phrase(text,text))
        self.assertFalse(copied_phrase('another short sentence',text))
if __name__=='__main__':unittest.main()
