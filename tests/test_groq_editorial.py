"""Offline test of Groq editorial worker; never contacts any API."""
import sys,sqlite3,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
import groq_editorial as g
db=sqlite3.connect(':memory:')
db.executescript(g.DDL+"""
CREATE TABLE editorial_batch_items(ordinal INTEGER,topic_key TEXT,lang TEXT);
CREATE TABLE rewrite_enriched(qid TEXT,lang TEXT,title TEXT,body TEXT,evidence TEXT,source_url TEXT);
CREATE TABLE rewrite_tasks(topic_key TEXT,lang TEXT,state TEXT);
CREATE TABLE longform_articles(topic_key TEXT,lang TEXT,title TEXT,body TEXT,evidence_json TEXT,review_state TEXT,PRIMARY KEY(topic_key,lang));
""")
for i in range(3):
    key='Q'+str(i+1)
    db.execute('INSERT INTO editorial_batch_items VALUES(?,?,?)',(i+1,key,'cs'))
    db.execute('INSERT INTO rewrite_enriched VALUES(?,?,?,?,?,?)',(key,'cs','Test','Test facts','{}','https://example.invalid'))
    db.execute('INSERT INTO rewrite_tasks VALUES(?,?,?)',(key,'cs','needs_review'))
db.commit()
with patch.object(g,'sync',lambda d:None):
    body=' '.join(['Test']*710)+'\n\n## A\n\nText\n\n## B\n\nText\n\n## C\n\nText'
    assert g.run(db,'fake',1,transport=lambda *a:body,sleep=lambda n:None)==1
    assert db.execute('SELECT review_state FROM longform_articles').fetchone()==('needs_review',)
    assert db.execute('SELECT state FROM rewrite_tasks WHERE topic_key=?',('Q1',)).fetchone()==('needs_review',)
    assert g.run(db,'fake',1,transport=lambda *a: (_ for _ in ()).throw(AssertionError('rate guard failed')))==0
    db.execute('UPDATE author_api_attempts SET created=?',(int(time.time())-70,));db.commit()
    assert g.run(db,'fake',1,transport=lambda *a:'INSUFFICIENT_EVIDENCE',sleep=lambda n:None)==0
    assert db.execute('SELECT reason FROM author_blocked').fetchone()==('insufficient_evidence',)
    db.execute('UPDATE author_api_attempts SET created=?',(int(time.time())-70,))
    db.executemany("INSERT INTO author_api_attempts(created,topic_key,lang,reserved,result) VALUES(?,?,?,?,?)",[(int(time.time())-70,'Q0','cs',6000,'test')]*10);db.commit()
    assert g.run(db,'fake',1,transport=lambda *a: (_ for _ in ()).throw(AssertionError('daily guard failed')))==0
    assert db.execute('SELECT count(*) FROM longform_articles').fetchone()==(1,)
print('PASS: offline draft-only, rate guard, insufficient evidence, rolling budget')
