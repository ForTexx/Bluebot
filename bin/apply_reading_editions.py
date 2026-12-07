"""Apply reviewed reading editions to a public SQLite copy, not editorial drafts."""
import argparse,json,sqlite3
from pathlib import Path
LANGS={'cs','sk','en','pl','de','uk'}
def apply(db,seed,manifest,additions=None):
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
            if additions:
                incoming=json.loads(additions.read_text())
                for topic in sorted({r['topic'] for r in incoming}):
                    group=[r for r in incoming if r['topic']==topic]
                    assert len(group)==6 and {r['lang'] for r in group}==LANGS
                    assert all(len(r['body'].split())>=200 and r['body'].count('\n## ')>=3 for r in group)
                    meta=group[0]
                    fields=('category','period','start_year','end_year','wikidata')
                    assert all(tuple(r[k] for k in fields)==tuple(meta[k] for k in fields) for r in group)
                    d.execute("INSERT OR IGNORE INTO topics(id,category,period,start_year,end_year,sources,wikidata) VALUES(?,?,?,?,?,?,?)",(topic,meta['category'],meta['period'],meta['start_year'],meta['end_year'],'',meta['wikidata']))
                    assert d.execute("SELECT category,period,start_year,end_year,wikidata FROM topics WHERE id=?",(topic,)).fetchone()==tuple(meta[k] for k in fields)
                    for r in group:
                        d.execute("INSERT OR IGNORE INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) VALUES(?,?,?,?,?,?,?,date('now'),'published')",(topic,r['lang'],r['slug'],r['title'],r['date_label'],r['body'],r['aliases']))
                        assert d.execute("SELECT status FROM articles WHERE topic=? AND lang=?",(topic,r['lang'])).fetchone()==('published',)
                        assert d.execute("SELECT rowid FROM article_fts WHERE article_fts MATCH ? AND rowid=(SELECT id FROM articles WHERE topic=? AND lang=?)",('"'+r['title'].split()[0].replace('"','')+'"',topic,r['lang'])).fetchone() is not None
                    print('TIMELINE_ADDITION',topic,6,flush=True)
            assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not d.execute('PRAGMA foreign_key_check').fetchall()
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('db',type=Path);p.add_argument('seed',type=Path);p.add_argument('manifest',type=Path);p.add_argument('--additions',type=Path);a=p.parse_args();apply(a.db,a.seed,a.manifest,a.additions)
