import sqlite3,sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'bin'))
from editorial_drafts import draft, save, DDL
def stmt(year,precision=9):
 return {'rank':'normal','mainsnak':{'datavalue':{'value':{'time':year+'-00-00T00:00:00Z','precision':precision,'calendarmodel':'http://www.wikidata.org/entity/Q1985727'}}}}
e={'id':'Q123','labels':{'cs':{'value':'Zkouška'},'en':{'value':'Example'}},'claims':{'P571':[stmt('+1900')],'P582':[stmt('+1950')],'P585':[stmt('+1901'),stmt('+1902')]}}
rows=draft(e);assert len(rows)==2;assert rows[0][4]==1900;assert '1901' not in rows[0][3]
db=sqlite3.connect(':memory:');db.executescript(DDL);save(db,e);db.execute("UPDATE editorial_drafts SET body='Rucni text', state='approved' WHERE lang='cs'");save(db,e);assert db.execute("SELECT body FROM editorial_drafts WHERE lang='cs'").fetchone()[0]=='Rucni text'
assert not draft({'id':'Q123','claims':{},'labels':e['labels']})
print('PASS: conflicting dates ignored; original draft sentences; no fabricated dates; editorial changes protected')
