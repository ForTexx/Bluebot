import sqlite3,json,pathlib,tempfile
root=pathlib.Path(__file__).resolve().parents[1]
rows=json.loads((root/'private/seed.json').read_text())
def load(db):
 db.executescript((root/'private/schema.sql').read_text())
 for r in rows:
  db.execute('INSERT OR IGNORE INTO topics VALUES(?,?,?,?,?,?,?)',tuple(r[k] for k in ('topic','category','period','start_year','end_year','source','wikidata')))
  db.execute("INSERT OR IGNORE INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) VALUES(?,?,?,?,?,?,?,date('now'),'published')",tuple(r[k] for k in ('topic','lang','slug','title','date_label','body','aliases')))
 db.commit()
def test(db):
 load(db);load(db)
 assert db.execute('SELECT count(*) FROM articles').fetchone()[0]==len(rows)==150
 assert db.execute('SELECT count(distinct lang) FROM articles').fetchone()[0]==6
 assert db.execute('SELECT count(*) FROM editions').fetchone()[0]==0
 assert db.execute('SELECT count(*) FROM topics').fetchone()[0]==25
 select="SELECT a.title FROM articles a JOIN topics t ON t.id=a.topic WHERE a.status='published' AND a.lang=?"
 for q in ['vznik zeme','Vznik Země']:
  expr=' AND '.join('"'+v+'"*' for v in q.split())
  sql=select+" AND a.id IN (SELECT rowid FROM article_fts WHERE article_fts MATCH ?) ORDER BY CASE WHEN lower(a.title)=lower(?) THEN 0 ELSE 1 END,(SELECT bm25(article_fts,10,5,1) FROM article_fts WHERE article_fts MATCH ? AND rowid=a.id), t.start_year,t.id LIMIT 200"
  assert db.execute(sql,('cs',expr,q,expr)).fetchone()[0]=='Vznik Země'
 assert db.execute(select+' ORDER BY t.start_year,t.end_year,t.id',('cs',)).fetchone()[0]=='Vznik vesmíru'
 assert db.execute(select+' AND t.category=? ORDER BY t.start_year,t.end_year,t.id',('cs','space')).fetchall()==[('Vznik vesmíru',),('Vznik sluneční soustavy',),('Vznik Země',)]
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 db.execute("UPDATE articles SET body='Rucni redakcni uprava' WHERE topic='earth' AND lang='cs'");load(db)
 assert db.execute("SELECT body FROM articles WHERE topic='earth' AND lang='cs'").fetchone()[0]=='Rucni redakcni uprava'
 assert db.execute("SELECT count(*) FROM article_fts WHERE article_fts MATCH 'redakcni'").fetchone()[0]==1
 print('PASS: 150 rows, 6 languages, order, filters, FTS diacritics, rank, idempotence, editorial preservation, index updates, integrity.')
if __name__=='__main__':
 with sqlite3.connect(':memory:') as db:test(db)
 with sqlite3.connect(root/'private/content.sqlite') as db:load(db)
