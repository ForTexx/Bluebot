import json,sqlite3,pathlib,datetime,collections
root=pathlib.Path('private')
rows=json.loads((root/'chatgpt-articles.json').read_text())
langs={'cs','sk','en','de','pl','uk'}
groups=collections.defaultdict(list)
for r in rows:
    assert r['body'].count('## ')>=3 and len(r['body'].split())>=150 and r['source'].startswith('https://')
    groups[r['topic']].append(r)
with sqlite3.connect(root/'render-snapshot.sqlite') as db:
    db.execute('PRAGMA foreign_keys=ON')
    with db:
        for topic,rs in groups.items():
            assert len(rs)==6 and {r['lang'] for r in rs}==langs
            r=rs[0]
            assert all((v['category'],v['period'],v['start_year'],v['end_year'])==(r['category'],r['period'],r['start_year'],r['end_year']) for v in rs)
            db.execute("INSERT INTO topics(id,category,period,start_year,end_year,sources,wikidata) VALUES(?,?,?,?,?,'',NULL) ON CONFLICT(id) DO NOTHING",(topic,r['category'],r['period'],r['start_year'],r['end_year']))
            for v in rs:
                db.execute("INSERT INTO articles(topic,lang,slug,title,date_label,body,aliases,updated,status) VALUES(?,?,?,?,?,?,?,?,'published') ON CONFLICT(topic,lang) DO NOTHING",(topic,v['lang'],v['slug'],v['title'],v['date_label'],v['body'],v['aliases'],datetime.datetime.now(datetime.timezone.utc).isoformat()))
            assert db.execute("SELECT count(*) FROM articles WHERE topic=? AND status='published'",(topic,)).fetchone()[0]==6
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
    stats=json.loads((root/'render-stats.json').read_text())
    stats['published_texts']=db.execute("SELECT count(*) FROM articles WHERE status='published'").fetchone()[0]
    stats['topic_count']=db.execute('SELECT count(*) FROM topics').fetchone()[0]
    (root/'render-stats.json').write_text(json.dumps(stats,indent=2)+'\n')
    print('SQLITE_PUBLISHED',json.dumps(stats))
