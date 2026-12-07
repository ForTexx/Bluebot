"""Apply reviewed reading editions to a public SQLite copy, not editorial drafts."""
import argparse,json,sqlite3
from pathlib import Path
LANGS={'cs','sk','en','pl','de','uk'}
def apply(db,seed,manifest):
    rows=json.loads(seed.read_text())
    topics=json.loads(manifest.read_text())
    assert isinstance(topics,dict) and topics
    with sqlite3.connect(db) as d:
        d.execute('PRAGMA foreign_keys=ON')
        with d:
            for topic,minimum in topics.items():
                group=[r for r in rows if r['topic']==topic]
                assert len(group)==6 and {r['lang'] for r in group}==LANGS
                assert all(len(r['body'].split())>=minimum and r['body'].count('\n## ')>=3 for r in group)
                for r in group:
                    old=d.execute("SELECT body FROM articles WHERE topic=? AND lang=? AND status='published'",(topic,r['lang'])).fetchone()
                    assert old is not None, (topic,r['lang'])
                    # Never replace longer editorial revisions with a shorter version.
                    if len(r['body'])>=len(old[0]) and r['body']!=old[0]:
                        d.execute("UPDATE articles SET body=?,updated=date('now') WHERE topic=? AND lang=? AND status='published'",(r['body'],topic,r['lang']))
                print('READING_EDITION',topic, len(group),flush=True)
            assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not d.execute('PRAGMA foreign_key_check').fetchall()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);p.add_argument('seed',type=Path);p.add_argument('manifest',type=Path);a=p.parse_args();apply(a.db,a.seed,a.manifest)
