"""Merge a trusted exported wiki checkpoint into existing myBlueBot SQLite, non-destructively."""
import argparse,sqlite3,pathlib,json
ROOT=pathlib.Path(__file__).resolve().parents[1]
from wiki_inventory import DDL

def merge(target,checkpoint):
    with sqlite3.connect(target) as db:
        db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA busy_timeout=10000')
        db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(DDL)
        db.execute('ATTACH DATABASE ? AS incoming',(str(pathlib.Path(checkpoint).resolve()),))
        assert db.execute('PRAGMA incoming.integrity_check').fetchone()[0]=='ok'
        with db:
            db.execute('INSERT OR IGNORE INTO topics SELECT * FROM incoming.topics')
            db.execute('INSERT OR IGNORE INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) SELECT topic,lang,slug,title,date_label,body,aliases,updated,status FROM incoming.articles')
            db.execute('INSERT OR IGNORE INTO editions SELECT * FROM incoming.editions')
            db.execute('INSERT OR IGNORE INTO wiki_candidates SELECT * FROM incoming.wiki_candidates')
            # Never roll a locally advanced cursor back to an older checkpoint.
            db.execute('INSERT OR IGNORE INTO wiki_progress SELECT * FROM incoming.wiki_progress')
            db.execute('UPDATE wiki_progress SET pages=(SELECT count(*) FROM wiki_candidates WHERE edition=wiki_progress.edition)')
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        print('Published articles:',db.execute("SELECT count(*) FROM articles WHERE status='published'").fetchone()[0])
        print('Metadata candidates:',db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0])
        print('Identified editions:',db.execute('SELECT count(*) FROM editions').fetchone()[0])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('checkpoint',type=pathlib.Path);p.add_argument('--db',type=pathlib.Path,default=ROOT/'private/content.sqlite');a=p.parse_args();merge(a.db,a.checkpoint)
