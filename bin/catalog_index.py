"""Install or rebuild an FTS5 index for imported Wikipedia titles."""
import argparse,sqlite3
from pathlib import Path
from wiki_inventory import DDL
ROOT=Path(__file__).resolve().parents[1]
SQL="""CREATE VIRTUAL TABLE IF NOT EXISTS wiki_title_fts USING fts5(title, content='wiki_candidates', content_rowid='rowid', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS wiki_title_ai AFTER INSERT ON wiki_candidates BEGIN INSERT INTO wiki_title_fts(rowid,title) VALUES(new.rowid,new.title); END;
CREATE TRIGGER IF NOT EXISTS wiki_title_ad AFTER DELETE ON wiki_candidates BEGIN INSERT INTO wiki_title_fts(wiki_title_fts,rowid,title) VALUES('delete',old.rowid,old.title); END;
CREATE TRIGGER IF NOT EXISTS wiki_title_au AFTER UPDATE ON wiki_candidates BEGIN INSERT INTO wiki_title_fts(wiki_title_fts,rowid,title) VALUES('delete',old.rowid,old.title); INSERT INTO wiki_title_fts(rowid,title) VALUES(new.rowid,new.title); END;"""
def install(db):
    db.executescript(DDL)
    db.executescript(SQL)
    with db: db.execute("INSERT INTO wiki_title_fts(wiki_title_fts) VALUES('rebuild')")
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,default=ROOT/'private/content.sqlite');a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.executescript((ROOT/'private/schema.sql').read_text());install(db)
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        print('Catalogue title index:',db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0])
