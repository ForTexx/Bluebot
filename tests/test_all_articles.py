import json,sqlite3,tempfile,pathlib,sys
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'bin'))
from all_articles import queue,from_dump,report
from wiki_inventory import DDL
db=sqlite3.connect(':memory:')
db.executescript((root/'private/schema.sql').read_text());db.executescript(DDL)
db.executemany("INSERT INTO editions(code,url) VALUES(?,?)",[('cs','https://cs.wikipedia.org'),('en','https://en.wikipedia.org')])
db.executemany("INSERT INTO wiki_candidates(edition,pageid,title,wikidata) VALUES(?,?,?,?)",[('cs',1,'Test','Q1'),('en',2,'Example','Q1'),('cs',3,'Neznámé',None)])
queue(db);queue(db)
assert report(db)['language_tasks']==12
assert report(db)['imported_titles']==3
assert report(db)['states']=={'needs_facts':6,'needs_identity':6}
def label(l,v):return {'language':l,'value':v}
def rel(q):return {'rank':'normal','mainsnak':{'datavalue':{'value':{'id':q}}}}
e={'id':'Q1','labels':{'cs':label('cs','Test'),'en':label('en','Example')},'claims':{'P31':[rel('Q2')]}}
r={'id':'Q2','labels':{'cs':label('cs','Kniha'),'en':label('en','Book')}}
with tempfile.TemporaryDirectory() as d:
 p=pathlib.Path(d)/'data.json'
 p.write_text('[\n'+json.dumps(r)+',\n'+json.dumps(e)+'\n]\n')
 from_dump(db,p)
 assert db.execute("SELECT body FROM rewrite_enriched WHERE lang='cs'").fetchone()[0].endswith('Typ: Kniha.')
 assert db.execute('SELECT count(*) FROM rewrite_enriched WHERE year IS NULL').fetchone()[0]==2
 from_dump(db,p)
 assert report(db)['enriched_drafts']==2
 assert report(db)['states']['needs_review']==2
 assert report(db)['published']==0
print('PASS: all titles mapped, deduplication, six-language tasks, undated facts, review-only output')
