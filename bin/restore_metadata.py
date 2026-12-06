"""Restore bundled API metadata, keeping existing records and cursor state."""
import argparse,json,sqlite3,pathlib
from wiki_inventory import DDL
ROOT=pathlib.Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--db',type=pathlib.Path,default=ROOT/'private/content.sqlite');a=p.parse_args()
metadata=json.loads((ROOT/'private/wiki-checkpoint.json').read_text())
with sqlite3.connect(a.db) as db:
    db.execute('PRAGMA foreign_keys=ON');db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(DDL)
    with db:
        for table,cols in [('editions',['code','url','status','checked']),('wiki_candidates',['edition','pageid','title','wikidata','seen']),('wiki_progress',['edition','continuation','complete','pages'])]:
            db.executemany(f'INSERT OR IGNORE INTO {table} ({",".join(cols)}) VALUES ({",".join("?" for _ in cols)})',([r[k] for k in cols] for r in metadata[table]))
        db.execute('UPDATE wiki_progress SET pages=(SELECT count(*) FROM wiki_candidates WHERE edition=wiki_progress.edition)')
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert not db.execute('PRAGMA foreign_key_check').fetchall()
    print('Restored metadata:',db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0])
