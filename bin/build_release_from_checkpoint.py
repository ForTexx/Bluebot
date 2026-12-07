"""Build a public-only release from a validated private editorial checkpoint."""
import argparse,json,sqlite3
from pathlib import Path
from editorial_batches import export as export_batches
from apply_reading_editions import apply
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint',type=Path,required=True)
    p.add_argument('--batch-dir',type=Path,required=True)
    p.add_argument('--snapshot',type=Path,required=True)
    p.add_argument('--stats',type=Path,required=True)
    a=p.parse_args()
    assert a.checkpoint.is_file() and a.checkpoint.resolve()!=a.snapshot.resolve()
    with sqlite3.connect(a.checkpoint) as db:
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        before={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('rewrite_tasks','rewrite_enriched','wiki_candidates','rewrite_facts')}
        assert before['rewrite_tasks']>=37836 and before['rewrite_enriched']>=30816 and before['wiki_candidates']>=11780 and before['rewrite_facts']>=5525
    apply(a.checkpoint,ROOT/'private/seed.json',ROOT/'private/reading-editions.json',ROOT/'private/timeline-additions.json')
    with sqlite3.connect(a.checkpoint) as db:
        db.execute('PRAGMA foreign_keys=ON')
        # Retain internal provenance of additions, never expose it in the public snapshot.
        additions=json.loads((ROOT/'private/timeline-additions.json').read_text())
        with db:
            for r in additions:
                db.execute("UPDATE topics SET sources=? WHERE id=? AND sources=''",(r['source'],r['topic']))
        batches=export_batches(db,a.batch_dir)
        assert all(b['items']<=1000 for b in batches)
        assert sum(b['items'] for b in batches)>=before['rewrite_tasks']
        assert all(db.execute('SELECT count(*) FROM '+t).fetchone()[0]>=n for t,n in before.items())
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
    if a.snapshot.exists():a.snapshot.unlink()
    with sqlite3.connect(a.snapshot) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript((ROOT/'private/schema.sql').read_text())
        db.execute('ATTACH DATABASE ? AS incoming',(str(a.checkpoint.resolve()),))
        with db:
            db.execute("INSERT INTO topics SELECT id,category,period,start_year,end_year,'',NULL FROM incoming.topics WHERE id IN (SELECT topic FROM incoming.articles WHERE status='published')")
            db.execute("INSERT INTO articles SELECT * FROM incoming.articles WHERE status='published'")
            db.executescript('CREATE INDEX IF NOT EXISTS article_lang_status_topic ON articles(lang,status,topic); CREATE INDEX IF NOT EXISTS topic_chronology ON topics(start_year,end_year,id);')
        expected=db.execute("SELECT count(*) FROM incoming.articles WHERE status='published'").fetchone()[0]
        actual=db.execute('SELECT count(*) FROM articles').fetchone()[0]
        assert actual==expected and actual>=156
        assert db.execute("SELECT count(*) FROM topics WHERE sources<>'' OR wikidata IS NOT NULL").fetchone()[0]==0
        assert db.execute("SELECT count(*) FROM sqlite_master WHERE name LIKE 'rewrite_%' OR name LIKE 'editorial_%' OR name LIKE 'wiki_%'").fetchone()[0]==0
        assert db.execute("SELECT count(*) FROM articles WHERE status!='published'").fetchone()[0]==0
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert db.execute("SELECT count(*) FROM article_fts WHERE article_fts MATCH 'berlinske'").fetchone()[0]>0
        db.execute('DETACH DATABASE incoming')
        db.execute('VACUUM')
        stats={'schema_version':2,'published_texts':actual,'topic_count':db.execute('SELECT count(*) FROM topics').fetchone()[0],'public_only':True}
    a.stats.write_text(json.dumps(stats,indent=2)+'\n')
    print(json.dumps({'public':stats,'private_checkpoint':before,'batches':len(batches)},ensure_ascii=False))
if __name__=='__main__':main()
