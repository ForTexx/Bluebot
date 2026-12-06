import sqlite3,sys,pathlib
root=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'bin'))
from catalog_index import install
from wiki_inventory import ingest
with sqlite3.connect(':memory:') as d:
 d.executescript((root/'private/schema.sql').read_text());install(d)
 d.execute("INSERT INTO editions(code,url) VALUES('cs','https://cs.wikipedia.org')")
 ingest(d,'cs',{'query':{'pages':[{'pageid':1,'ns':0,'title':'Vznik Země'},{'pageid':2,'ns':0,'title':'!!!'}]}})
 assert d.execute("SELECT title FROM wiki_title_fts WHERE wiki_title_fts MATCH 'vznik zeme'").fetchone()[0]=='Vznik Země'
 d.execute("UPDATE wiki_candidates SET title='Nový název' WHERE pageid=1")
 assert d.execute("SELECT count(*) FROM wiki_title_fts WHERE wiki_title_fts MATCH 'vznik'").fetchone()[0]==0
 assert d.execute("SELECT title FROM wiki_title_fts WHERE wiki_title_fts MATCH 'novy nazev'").fetchone()[0]=='Nový název'
 d.execute('DELETE FROM wiki_candidates WHERE pageid=1')
 assert d.execute("SELECT count(*) FROM wiki_title_fts WHERE wiki_title_fts MATCH 'novy'").fetchone()[0]==0
print('PASS: FTS5 catalogue, diacritics and insert/update/delete synchronization')
