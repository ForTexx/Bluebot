import json, sqlite3, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
from translate_all_editions import connect, prepare, migrate, report
class SQLiteTranslationTest(unittest.TestCase):
    def test_resume_and_migration(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); source=p/'source.sqlite'; catalogue=p/'catalogue.sqlite'
            with sqlite3.connect(source) as s:
                s.execute("CREATE TABLE articles(topic,lang,slug,title,body,date_label,status)")
                s.executemany("INSERT INTO articles VALUES(?,?,?,?,?,?,?)", [('earth','en','earth','Earth','Original article','4 billion years','published'),('earth','cs','zeme','Země','Původní článek','4 miliardy let','published')])
            with sqlite3.connect(catalogue) as c:
                c.execute('CREATE TABLE editions(code)')
                c.executemany('INSERT INTO editions VALUES(?)',[('en',),('cs',),('de',),('ja',)])
            with connect(p/'translations.sqlite') as d:
                prepare(d,source,catalogue)
                self.assertEqual(d.execute('SELECT count(*) FROM translations').fetchone()[0],6)
                self.assertEqual(d.execute("SELECT count(*) FROM translations WHERE state='published'").fetchone()[0],2)
                digest=d.execute("SELECT source_sha256 FROM translations WHERE lang='de'").fetchone()[0]
                f=p/'drafts/earth/de.json';f.parent.mkdir(parents=True)
                f.write_text(json.dumps(dict(topic='earth',lang='de',source_sha256=digest,title='Erde',body='Übersetzter Artikel',date_label='4 Milliarden',engine='test',state='needs_review')))
                migrate(d,p);prepare(d,source,catalogue);migrate(d,p)
                self.assertEqual(d.execute("SELECT body,state FROM translations WHERE lang='de'").fetchone(),('Übersetzter Artikel','needs_review'))
                self.assertEqual(d.execute("SELECT body FROM translations WHERE lang='cs'").fetchone()[0],'Původní článek')
                self.assertEqual(d.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                report(d,p);self.assertEqual(json.loads((p/'coverage.json').read_text())['tasks'],6)
            with sqlite3.connect(source) as s:s.execute("UPDATE articles SET body='Changed source' WHERE lang='en'")
            with connect(p/'translations.sqlite') as d:
                prepare(d,source,catalogue);migrate(d,p)
                self.assertEqual(d.execute("SELECT body,state FROM translations WHERE lang='de'").fetchone(),(None,'pending'))
if __name__=='__main__':unittest.main()
