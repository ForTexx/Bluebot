"""Read official Wikidata JSON dumps locally, without querying live services."""
import argparse,bz2,gzip,json,sqlite3
from pathlib import Path
from editorial_drafts import DDL,save
from wiki_inventory import DDL as INVENTORY_DDL
ROOT=Path(__file__).resolve().parents[1]
def scan(db,path,limit=0):
    db.executescript(DDL)
    wanted={r[0] for r in db.execute("SELECT DISTINCT wikidata FROM wiki_candidates WHERE wikidata IS NOT NULL AND wikidata NOT IN (SELECT qid FROM editorial_queue)")}
    processed=0
    if not wanted:return 0
    opener=bz2.open if str(path).endswith('.bz2') else gzip.open if str(path).endswith('.gz') else open
    with opener(path,'rt',encoding='utf-8') as f:
        for line in f:
            line=line.strip().rstrip(',')
            if not line or line in ('[',']'):continue
            e=json.loads(line)
            if e.get('id') not in wanted:continue
            save(db,e)
            wanted.remove(e['id'])
            processed+=1
            if not wanted or (limit and processed>=limit):break
    return processed
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,required=True)
    p.add_argument('--dump',type=Path,required=True)
    p.add_argument('--limit',type=int,default=0)
    a=p.parse_args()
    if a.limit<0:p.error('limit must be nonnegative')
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript((ROOT/'private/schema.sql').read_text())
        db.executescript(INVENTORY_DDL)
        print('Matched entities:',scan(db,a.dump,a.limit))
        print('Draft rows:',db.execute('SELECT count(*) FROM editorial_drafts').fetchone()[0])
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
if __name__=='__main__':main()
