"""Export only published articles and public catalogue metadata into a fresh Render SQLite."""
import argparse,json,sqlite3
from pathlib import Path
from wiki_inventory import DDL
from catalog_index import install
ROOT=Path(__file__).resolve().parents[1]
def export(source,target):
    source=Path(source).resolve();target=Path(target).resolve()
    if source==target or not source.is_file():raise ValueError('Valid distinct source required')
    if target.exists():raise FileExistsError(target)
    with sqlite3.connect(target) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(DDL)
        db.execute('ATTACH DATABASE ? AS incoming',(str(source),))
        if db.execute('PRAGMA incoming.integrity_check').fetchone()[0]!='ok':raise ValueError('Bad checkpoint')
        with db:
            db.execute("INSERT INTO topics SELECT id,category,period,start_year,end_year,'',wikidata FROM incoming.topics WHERE id IN (SELECT topic FROM incoming.articles WHERE status='published')")
            db.execute("INSERT INTO articles SELECT * FROM incoming.articles WHERE status='published'")
            for t in ('editions','wiki_candidates','wiki_progress'):
                db.execute(f'INSERT INTO main.{t} SELECT * FROM incoming.{t}')
            stats={'published_texts':db.execute('SELECT count(*) FROM articles').fetchone()[0],
                'catalogue_titles':db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0],
                'edition_count':db.execute('SELECT count(*) FROM editions').fetchone()[0]}
            assert stats['published_texts']==db.execute("SELECT count(*) FROM incoming.articles WHERE status='published'").fetchone()[0]
            assert stats['catalogue_titles']==db.execute('SELECT count(*) FROM incoming.wiki_candidates').fetchone()[0]
            assert stats['published_texts']>=150 and stats['catalogue_titles']>=11780
        db.execute('DETACH DATABASE incoming')
        install(db)
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert db.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE 'editorial_%' OR name LIKE 'rewrite_%'").fetchone()[0]==0
        assert db.execute("SELECT count(*) FROM articles WHERE status!='published'").fetchone()[0]==0
        print(json.dumps(stats))
        return stats
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('target',type=Path);p.add_argument('--stats',type=Path,required=True);a=p.parse_args()
    a.stats.write_text(json.dumps(export(a.source,a.target),indent=2)+'\n')
