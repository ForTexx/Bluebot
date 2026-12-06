import argparse, json, sqlite3
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);a=p.parse_args()
 db=sqlite3.connect(a.db);db.execute('PRAGMA foreign_keys=ON');db.executescript((ROOT/'private/schema.sql').read_text())
 rows=json.loads((ROOT/'private/original-articles.json').read_text())
 keys=('topic','category','period','start_year','end_year','source','wikidata')
 article_keys=('topic','lang','slug','title','date_label','body','aliases')
 with db:
  for r in rows:
   assert r['body'].strip() and r['source'].startswith('https://') and r['start_year']<=r['end_year']
   db.execute('INSERT OR IGNORE INTO topics VALUES(?,?,?,?,?,?,?)',tuple(r[k] for k in keys))
   db.execute("INSERT OR IGNORE INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) VALUES(?,?,?,?,?,?,?,date('now'),'published')",tuple(r[k] for k in article_keys))
 assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 print('ORIGINAL_ROWS',len(rows))
 for row in db.execute("SELECT a.lang,count(*) FROM articles a WHERE a.status='published' GROUP BY a.lang ORDER BY a.lang"):print(*row)
if __name__=='__main__':main()
