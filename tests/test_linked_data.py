import pathlib,sqlite3,sys
root=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'bin'))
from editorial_linked_data import run
from wiki_inventory import DDL
db=sqlite3.connect(':memory:');db.executescript((root/'private/schema.sql').read_text());db.executescript(DDL)
db.execute("INSERT INTO editions(code,url) VALUES('cs','https://cs.wikipedia.org')")
db.execute("INSERT INTO wiki_candidates(edition,pageid,title,wikidata) VALUES('cs',1,'Test','Q1')")
e={'id':'Q1','labels':{'cs':{'value':'Zkouška'}},'claims':{'P571':[{'rank':'normal','mainsnak':{'datavalue':{'value':{'precision':9,'calendarmodel':'http://www.wikidata.org/entity/Q1985727','time':'+1900-00-00T00:00:00Z'}}}}]}}
assert run(db,'test',1,loader=lambda q,a:e,delay=0)==(1,1)
assert run(db,'test',1,loader=lambda q,a:e,delay=0)==(0,0)
assert db.execute('SELECT count(*) FROM articles').fetchone()[0]==0
assert db.execute("SELECT state FROM editorial_drafts").fetchone()[0]=='needs_review'
print('PASS: linked-data retrieval queue, no auto-publication, idempotency')
