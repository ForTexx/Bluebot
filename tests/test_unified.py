import sqlite3,pathlib,json
root=pathlib.Path(__file__).resolve().parents[1]
with sqlite3.connect(root/'private/content.sqlite') as db:
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 assert not db.execute('PRAGMA foreign_key_check').fetchall()
 assert db.execute("SELECT lang,count(*) FROM articles WHERE status='published' GROUP BY lang ORDER BY lang").fetchall()==[(l,22) for l in ['cs','de','en','pl','sk','uk']]
 assert db.execute('SELECT count(*) FROM topics').fetchone()[0]==22
 assert db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]==661
 assert db.execute('SELECT count(DISTINCT edition) FROM wiki_candidates').fetchone()[0]==18
 assert db.execute('SELECT count(*) FROM editions').fetchone()[0]==348
 assert db.execute('SELECT count(*) FROM wiki_progress WHERE complete=1').fetchone()[0]==0
 assert db.execute("SELECT title FROM articles a JOIN topics t ON t.id=a.topic WHERE a.lang='cs' ORDER BY start_year,end_year,t.id LIMIT 1").fetchone()[0]=='Vznik vesmíru'
 assert db.execute("SELECT count(*) FROM article_fts WHERE article_fts MATCH 'gutenberg'").fetchone()[0]>0
 print('PASS: merged 132 article rows, 661 metadata entries, 348 edition records, correct timeline, FTS5, integrity')
