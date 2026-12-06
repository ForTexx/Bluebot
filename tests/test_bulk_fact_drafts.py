import json,sqlite3,pathlib,sys
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'bin'))
from bulk_fact_drafts import generate
from wiki_inventory import DDL
from all_articles import report
db=sqlite3.connect(':memory:')
db.executescript((root/'private/schema.sql').read_text());db.executescript(DDL)
db.execute("INSERT INTO editions(code,url) VALUES('cs','https://cs.wikipedia.org')")
db.execute("INSERT INTO wiki_candidates(edition,pageid,title,wikidata) VALUES('cs',1,'Test','Q1')")
def label(v):return {'value':v}
def rel(q):return {'rank':'normal','mainsnak':{'datavalue':{'value':{'id':q}}}}
entities={'Q1':{'id':'Q1','labels':{'cs':label('Test'),'en':label('Example')},'claims':{'P31':[rel('Q2')]}},'Q2':{'id':'Q2','labels':{'cs':label('Kniha'),'en':label('Book')}}}
def loader(ids,agent,props='labels|claims|info'):return {q:entities[q] for q in ids}
assert generate(db,'test',100,loader,pause=0)==1
assert report(db)['enriched_drafts']==2
assert report(db)['published']==0
assert db.execute("SELECT body FROM rewrite_enriched WHERE lang='cs'").fetchone()[0].endswith('Typ: Kniha.')
assert generate(db,'test',100,loader,pause=0)==0
assert report(db)['enriched_drafts']==2
print('PASS: batched fact retrieval, undated content, deduplication and review isolation')
