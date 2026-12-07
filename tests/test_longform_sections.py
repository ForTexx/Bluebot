import sys,unittest,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
from local_author_six import generate_long
class LongFormTests(unittest.TestCase):
    def test_merge_distinct_sections(self):
        parts=['## First\n\n'+'alpha '*400,'## Second\n\n'+'beta '*400,'## Third\n\n'+'gamma '*400]
        with patch('local_author_six.generate',side_effect=parts):
            body=generate_long('Test','Facts','{}','en','test',time.monotonic()+60)
        self.assertGreaterEqual(len(body.split()),1000)
        self.assertEqual(body.count('## '),3)
    def test_no_evidence(self):
        with patch('local_author_six.generate',return_value='INSUFFICIENT_EVIDENCE'):
            self.assertEqual(generate_long('Test','Facts','{}','en','test',time.monotonic()+60),'INSUFFICIENT_EVIDENCE')
    def test_duplicate_rejected(self):
        first='## First\n\n'+'alpha '*400
        with patch('local_author_six.generate',side_effect=[first,'## Again\n\n'+'alpha '*400,*['INSUFFICIENT_EVIDENCE']*3]):
            self.assertEqual(generate_long('Test','Facts','{}','en','test',time.monotonic()+60),first)
if __name__=='__main__':unittest.main()
