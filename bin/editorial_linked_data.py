"""Small, serial, review-only fetches using Wikidata's documented Linked Data Interface."""
import argparse,json,re,sqlite3,time,urllib.request,urllib.error
from pathlib import Path
from editorial_drafts import DDL,save
from wiki_inventory import DDL as WIKI_DDL
ROOT=Path(__file__).resolve().parents[1]
def select_ids(db,limit):
    return [r[0] for r in db.execute("""SELECT wikidata FROM wiki_candidates
       WHERE wikidata IS NOT NULL AND wikidata NOT IN (SELECT qid FROM editorial_queue)
       GROUP BY wikidata ORDER BY sum(edition IN ('cs','sk','en','pl','de','uk')) DESC,
       count(*) DESC,wikidata LIMIT ?""",(limit,)) if re.fullmatch(r'Q[1-9]\d*',r[0])]
def fetch(qid,agent):
    if not re.fullmatch(r'Q[1-9]\d*',qid):raise ValueError('Bad entity ID')
    url='https://www.wikidata.org/wiki/Special:EntityData/'+qid+'.json'
    req=urllib.request.Request(url,headers={'User-Agent':agent,'Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as resp:
        data=json.load(resp)
    if 'error' in data:raise RuntimeError('Wikidata error: '+str(data['error']))
    e=data.get('entities',{}).get(qid)
    if not isinstance(e,dict) or e.get('id')!=qid or 'missing' in e:return None
    return e
def run(db,agent,limit,loader=fetch,delay=2):
    db.executescript(DDL)
    scanned=drafts=0
    for qid in select_ids(db,limit):
        try:e=loader(qid,agent)
        except urllib.error.HTTPError as ex:
            if ex.code in (403,429,503):
                print('Service unavailable or rate limited; stop this batch:',ex.code,'Retry-After:',ex.headers.get('Retry-After'),flush=True)
                break
            if ex.code!=404:raise
            e=None
        if e is None:
            print('Unresolved entity:',qid,flush=True)
        else:
            drafts+=save(db,e);scanned+=1
        if delay:time.sleep(delay)
    print('ENTITIES_PROCESSED',scanned,'NEW_DRAFTS',drafts,flush=True)
    return scanned,drafts
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--agent',required=True);p.add_argument('--limit',type=int,default=20,choices=range(1,51));a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(WIKI_DDL)
        run(db,a.agent,a.limit)
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        print('DRAFT_TOTAL',db.execute('SELECT count(*) FROM editorial_drafts').fetchone()[0])
        print('No automatic publication.')
if __name__=='__main__':main()
