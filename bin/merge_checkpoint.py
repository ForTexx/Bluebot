"""Non-destructive merger of trusted myBlueBot SQLite checkpoints."""
import argparse,sqlite3,pathlib
from wiki_inventory import DDL
from editorial_drafts import DDL as EDITORIAL_DDL
ROOT=pathlib.Path(__file__).resolve().parents[1]
def merge(target,checkpoint,advance_verified=False):
    if pathlib.Path(target).resolve()==pathlib.Path(checkpoint).resolve():raise ValueError('Different database paths required')
    with sqlite3.connect(target) as db:
        db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA busy_timeout=10000')
        db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(DDL);db.executescript(EDITORIAL_DDL)
        db.execute('ATTACH DATABASE ? AS incoming',(str(pathlib.Path(checkpoint).resolve()),))
        if db.execute('PRAGMA incoming.integrity_check').fetchone()[0]!='ok':raise ValueError('Invalid source database')
        if db.execute('PRAGMA incoming.foreign_key_check').fetchall():raise ValueError('Invalid source relationships')
        with db:
            if advance_verified:
                missing=db.execute('SELECT count(*) FROM wiki_candidates c WHERE NOT EXISTS(SELECT 1 FROM incoming.wiki_candidates i WHERE i.edition=c.edition AND i.pageid=c.pageid)').fetchone()[0]
                inconsistent=db.execute('SELECT count(*) FROM incoming.wiki_progress p WHERE p.pages!=(SELECT count(*) FROM incoming.wiki_candidates c WHERE c.edition=p.edition)').fetchone()[0]
                regress=db.execute('SELECT count(*) FROM wiki_progress p WHERE NOT EXISTS(SELECT 1 FROM incoming.wiki_progress i WHERE i.edition=p.edition AND i.complete>=p.complete)').fetchone()[0]
                if missing or inconsistent or regress:raise ValueError('Not a trusted monotonic checkpoint')
            db.execute('INSERT OR IGNORE INTO topics SELECT * FROM incoming.topics')
            db.execute('INSERT OR IGNORE INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) SELECT topic,lang,slug,title,date_label,body,aliases,updated,status FROM incoming.articles')
            db.execute('INSERT OR IGNORE INTO editions SELECT * FROM incoming.editions')
            db.execute('INSERT OR IGNORE INTO wiki_candidates SELECT * FROM incoming.wiki_candidates')
            db.execute('INSERT OR IGNORE INTO wiki_progress SELECT * FROM incoming.wiki_progress')
            if advance_verified:
                db.execute('INSERT INTO wiki_progress SELECT * FROM incoming.wiki_progress WHERE 1 ON CONFLICT(edition) DO UPDATE SET continuation=excluded.continuation,complete=excluded.complete,pages=excluded.pages')
            db.execute('UPDATE wiki_progress SET pages=(SELECT count(*) FROM wiki_candidates WHERE edition=wiki_progress.edition)')
            tables={r[0] for r in db.execute("SELECT name FROM incoming.sqlite_master WHERE type='table'")}
            for name in ('editorial_queue','editorial_drafts'):
                if name in tables:
                    db.execute(f'INSERT OR IGNORE INTO main.{name} SELECT * FROM incoming.{name}')
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('Merged database failed validation')
        for name in ('articles','wiki_candidates','editions','editorial_drafts'):
            print(name,db.execute(f'SELECT count(*) FROM {name}').fetchone()[0])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('checkpoint',type=pathlib.Path);p.add_argument('--db',type=pathlib.Path,default=ROOT/'private/content.sqlite');p.add_argument('--advance-verified',action='store_true',help='Only for a trusted descendant of this exact inventory lineage');a=p.parse_args();merge(a.db,a.checkpoint,a.advance_verified)
