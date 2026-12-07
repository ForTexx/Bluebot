import tempfile,sys,time,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
from local_author_six import open_db,generate_saved
class SavedSections(unittest.TestCase):
    def test_persistence_resume_and_deduplication(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.sqlite'
            with open_db(p) as d,patch('local_author_six.generate',side_effect=['## One\n\n'+'one '*400,RuntimeError('interrupted')]):
                with self.assertRaises(RuntimeError):
                    generate_saved(d,'Q1','en','hash','Title','Facts','{}','model',time.monotonic()+120)
                self.assertEqual(d.execute('SELECT count(*) FROM article_sections WHERE word_count>0').fetchone()[0],1)
            with open_db(p) as d,patch('local_author_six.generate',side_effect=['## Two\n\n'+'two '*400,'## Three\n\n'+'three '*400]) as model:
                body,_=generate_saved(d,'Q1','en','hash','Title','Facts','{}','model',time.monotonic()+120)
                self.assertGreaterEqual(len(body.split()),1000)
                self.assertEqual(model.call_count,2)
                self.assertEqual(d.execute('SELECT count(*) FROM article_sections WHERE word_count>0').fetchone()[0],3)
                self.assertEqual(d.execute('PRAGMA integrity_check').fetchone()[0],'ok')
if __name__=='__main__':unittest.main()
