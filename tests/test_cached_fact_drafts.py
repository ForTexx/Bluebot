import json,sqlite3,pathlib,sys
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'bin'))
from cached_fact_drafts import run
from all_articles import queue
from wiki_inventory import DDL
db=sqlite3.connect(':memory:')
db.executescript((root/'private/schema.sql').read_text());db.executescript(DDL)
db.executemany("INSERT INTO editions(code,url) VALUES(?,?)",[('cs','https://cs.wikipedia.org'),('en','https://en.wikipedia.org')])
db.executemany("INSERT INTO wiki_candidates(edition,pageid,title,wikidata) VALUES(?,?,?,?)",[('en',1,'Example','Q1'),('cs',2,'Příklad','Q1')])
queue(db)
db.execute("INSERT INTO rewrite_facts VALUES(?,?,?,?,?)",('Q1','{"en":"Example"}','{"P571":1900}','{"P31":["Q2"]}',123))
db.execute("INSERT INTO rewrite_labels VALUES(?,?)",('Q2','{"en":"book"}'))
assert run(db)==6
assert run(db)==0
for lang,title,body,evidence in db.execute('SELECT lang,title,body,evidence FROM rewrite_enriched'):
    assert '1900' in body
    f=json.loads(evidence)['localization_fallback']
    if lang=='cs':assert title=='Příklad' and 'title' not in f and f['P31']['Q2']=='en'
    if lang=='de':assert f['title']=='en'
assert db.execute('SELECT count(*) FROM articles').fetchone()[0]==0
print('PASS: offline cached facts, explicit source-language fallback, no overwrites or publication')
