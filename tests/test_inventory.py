import importlib.util, pathlib, sqlite3
root=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('inventory',root/'bin/wiki_inventory.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
db=sqlite3.connect(':memory:');db.executescript((root/'private/schema.sql').read_text());db.executescript(m.DDL)
assert m.inventory(db,{'0':{'code':'cs','site':[{'code':'wiki','url':'https://cs.wikipedia.org'}]},'1':{'code':'xx','site':[{'code':'wiki','url':'https://xx.wikipedia.org','closed':True}]}})==1
first={'query':{'pages':[{'pageid':1,'ns':0,'title':'Země','pageprops':{'wikibase_item':'Q2'}}]},'continue':{'gapcontinue':'Zeměpis','continue':'gapcontinue||'}}
assert m.ingest(db,'cs',first)==1;assert m.ingest(db,'cs',first)==1
assert db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]==1
assert db.execute('SELECT complete,pages FROM wiki_progress').fetchone()==(0,1)
m.ingest(db,'cs',{'query':{'pages':[{'pageid':2,'ns':0,'title':'Zeměpis'}]}})
assert db.execute('SELECT complete,pages FROM wiki_progress').fetchone()==(1,2)
assert db.execute('SELECT count(*) FROM articles').fetchone()[0]==0
print('PASS: metadata inventory, exclusions, continuation, deduplication, completion, no automatic publication')
