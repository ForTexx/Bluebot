import gzip,json,pathlib,sqlite3,sys,tempfile
root=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'bin'))
from editorial_from_dump import scan
from wiki_inventory import DDL
db=sqlite3.connect(':memory:');db.executescript((root/'private/schema.sql').read_text());db.executescript(DDL)
db.execute("INSERT INTO editions(code,url) VALUES('cs','https://cs.wikipedia.org')")
db.execute("INSERT INTO wiki_candidates(edition,pageid,title,wikidata) VALUES('cs',1,'Test','Q1')")
e={'id':'Q1','labels':{'cs':{'value':'Test'}},'claims':{'P571':[{'rank':'normal','mainsnak':{'datavalue':{'value':{'precision':9,'calendarmodel':'http://www.wikidata.org/entity/Q1985727','time':'+1900-00-00T00:00:00Z'}}}}]}}
with tempfile.TemporaryDirectory() as d:
 p=pathlib.Path(d)/'data.json.gz'
 with gzip.open(p,'wt') as f:f.write('[\n'+json.dumps({'id':'Q2'})+',\n'+json.dumps(e)+'\n]\n')
 assert scan(db,p)==1
 assert scan(db,p)==0
 assert db.execute('SELECT count(*) FROM editorial_drafts').fetchone()[0]==1
 assert db.execute('SELECT count(*) FROM articles').fetchone()[0]==0
print('PASS: offline dump, deduplication, draft isolation')
