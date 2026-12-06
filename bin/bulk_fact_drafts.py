"""Generate review-only fact paragraphs using batched official Wikidata API."""
import argparse,json,sqlite3,time,urllib.error,sys
from email.utils import parsedate_to_datetime
from datetime import datetime,timezone
class TemporaryServiceError(RuntimeError):
    pass
from pathlib import Path
from all_articles import queue,labels,relations,paragraph,report
from editorial_drafts import facts,LANGS,save
from wiki_inventory import api
def get_entities(ids,agent,props='labels|claims|info'):
    for delay in (15,30,60):
        try:
            data=api('https://www.wikidata.org/w/api.php',{'action':'wbgetentities','ids':'|'.join(ids),'props':props,'languages':'|'.join(LANGS)},agent)
            return data.get('entities',{})
        except (RuntimeError,urllib.error.HTTPError) as e:
            if 'maxlag' not in str(e) and getattr(e,'code',0) not in (429,502,503,504):raise
            retry=getattr(e,'headers',{}).get('Retry-After','') if getattr(e,'headers',None) else ''
            if retry.isdigit():delay=max(delay,int(retry))
            elif retry:
                try:delay=max(delay,int((parsedate_to_datetime(retry)-datetime.now(timezone.utc)).total_seconds()))
                except (TypeError,ValueError,OverflowError):pass
            if delay>120:raise TemporaryServiceError('Service requests extended backoff; stop batch')
            print('Service backoff',delay,flush=True);time.sleep(delay)
    raise TemporaryServiceError('Service busy; stop batch without claiming completion')
def render_cached(db):
    with db:
        for q,n,y,r,v in db.execute('SELECT * FROM rewrite_facts'):
            db.executemany('INSERT OR IGNORE INTO rewrite_enriched(qid,lang,title,body,year,source_url,evidence) VALUES(?,?,?,?,?,?,?)',paragraph(db,q,json.loads(n),json.loads(y),json.loads(r),v))
    queue(db)

def generate(db,agent,limit,loader=get_entities,pause=2):
    queue(db)
    db.execute("CREATE TABLE IF NOT EXISTS rewrite_unavailable(qid TEXT PRIMARY KEY,reason TEXT NOT NULL)")
    ids=[r[0] for r in db.execute("""SELECT p.topic_key FROM rewrite_pages p
      LEFT JOIN rewrite_facts f ON f.qid=p.topic_key
      LEFT JOIN rewrite_unavailable u ON u.qid=p.topic_key
      WHERE p.topic_key LIKE 'Q%' AND f.qid IS NULL AND u.qid IS NULL
      GROUP BY p.topic_key ORDER BY sum(p.edition IN ('cs','sk','en','pl','de','uk')) DESC,count(*) DESC,p.topic_key LIMIT ?""",(limit,))]
    received=0
    try:
        for start in range(0,len(ids),20):
            batch=ids[start:start+20]
            items=loader(batch,agent)
            for q in batch:
                e=items.get(q,{})
                if 'missing' in e:
                    with db:db.execute('INSERT OR IGNORE INTO rewrite_unavailable VALUES(?,?)',(q,'explicit_missing_entity'))
                    continue
                if e.get('id')!=q:continue
                ls=labels(e)
                with db:
                    db.execute('INSERT OR IGNORE INTO rewrite_facts VALUES(?,?,?,?,?)',(q,json.dumps(ls,ensure_ascii=False),json.dumps(facts(e)),json.dumps(relations(e)),e.get('lastrevid')))
                    db.execute('INSERT OR IGNORE INTO rewrite_labels VALUES(?,?)',(q,json.dumps(ls,ensure_ascii=False)))
                    save(db,e)
                received+=1
            if pause:time.sleep(pause)
        needed=set()
        for (r,) in db.execute('SELECT relations FROM rewrite_facts'):
            for vals in json.loads(r).values():needed.update(vals)
        needed.difference_update(r[0] for r in db.execute('SELECT qid FROM rewrite_labels'))
        needed=sorted(needed)[:2000]
        for start in range(0,len(needed),50):
            batch=needed[start:start+50]
            items=loader(batch,agent,'labels')
            with db:
                for q in batch:
                    e=items.get(q,{})
                    if e.get('id')==q and 'missing' not in e:db.execute('INSERT OR IGNORE INTO rewrite_labels VALUES(?,?)',(q,json.dumps(labels(e),ensure_ascii=False)))
                    elif 'missing' in e:db.execute('INSERT OR IGNORE INTO rewrite_labels VALUES(?,?)',(q,'{}'))
            if pause:time.sleep(pause)
    finally:
        render_cached(db)
        print('REAL_ENTITIES_FETCHED',received,flush=True)
        print('LINKED_REMAINING',db.execute("SELECT count(DISTINCT p.topic_key) FROM rewrite_pages p LEFT JOIN rewrite_facts f ON f.qid=p.topic_key LEFT JOIN rewrite_unavailable u ON u.qid=p.topic_key WHERE p.topic_key LIKE 'Q%' AND f.qid IS NULL AND u.qid IS NULL").fetchone()[0],flush=True)
        print('EXPLICITLY_UNAVAILABLE',db.execute('SELECT count(*) FROM rewrite_unavailable').fetchone()[0],flush=True)
    return received
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--agent',required=True);p.add_argument('--limit',type=int,default=300,choices=range(1,1001));a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON')
        try:
            generate(db,a.agent,a.limit)
        except TemporaryServiceError as exc:
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            print('TEMPORARY_API_PAUSE:',exc,flush=True)
            print(json.dumps(report(db),ensure_ascii=False))
            sys.exit(75)
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        print(json.dumps(report(db),ensure_ascii=False))
