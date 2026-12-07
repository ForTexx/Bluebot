"""Persist editorial work queues. Facts are not long-form articles or approval."""
import argparse,json,sqlite3
from pathlib import Path
from all_articles import queue,report
from editorial_batches import assign
DDL="""CREATE TABLE IF NOT EXISTS editorial_work(
 topic_key TEXT NOT NULL,lang TEXT NOT NULL,stage TEXT NOT NULL,state TEXT NOT NULL,
 PRIMARY KEY(topic_key,lang,stage));
 CREATE INDEX IF NOT EXISTS editorial_work_pending ON editorial_work(stage,state,topic_key,lang);
 CREATE TABLE IF NOT EXISTS longform_articles(
 topic_key TEXT NOT NULL,lang TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,
 evidence_json TEXT NOT NULL,review_state TEXT NOT NULL DEFAULT 'needs_review',
 PRIMARY KEY(topic_key,lang));"""
def sync(db):
    queue(db);db.executescript(DDL)
    with db:
        for stage in ('facts','writing','translation','images','timeline','review','publication'):
            db.execute("INSERT OR IGNORE INTO editorial_work SELECT topic_key,lang,?,'pending' FROM rewrite_tasks",(stage,))
        db.execute("""UPDATE editorial_work SET state=CASE
          WHEN EXISTS(SELECT 1 FROM rewrite_tasks t WHERE t.topic_key=editorial_work.topic_key AND t.lang=editorial_work.lang AND t.state='needs_identity') THEN 'needs_identity'
          WHEN EXISTS(SELECT 1 FROM rewrite_tasks t WHERE t.topic_key=editorial_work.topic_key AND t.lang=editorial_work.lang AND t.state IN ('needs_review','approved','published')) THEN 'fact_draft_ready'
          ELSE 'needs_facts' END WHERE stage='facts' AND state NOT IN ('verified','done')""")
        db.execute("""UPDATE editorial_work SET state=CASE WHEN EXISTS(
          SELECT 1 FROM longform_articles a WHERE a.topic_key=editorial_work.topic_key AND a.lang=editorial_work.lang) THEN 'draft_ready'
          WHEN EXISTS(SELECT 1 FROM editorial_work f WHERE f.topic_key=editorial_work.topic_key AND f.lang=editorial_work.lang AND f.stage='facts' AND f.state IN ('fact_draft_ready','verified','done')) THEN 'ready_for_author'
          ELSE 'blocked_on_facts' END WHERE stage='writing' AND state NOT IN ('verified','done')""")
        db.execute("""DELETE FROM editorial_work WHERE state NOT IN ('verified','done') AND NOT EXISTS(SELECT 1 FROM rewrite_tasks t WHERE t.topic_key=editorial_work.topic_key AND t.lang=editorial_work.lang) AND NOT EXISTS(SELECT 1 FROM longform_articles a WHERE a.topic_key=editorial_work.topic_key AND a.lang=editorial_work.lang)""")
    batch_report=assign(db)
    out=report(db)
    out['editorial_batches']=batch_report
    out['editorial_batch_size']=1000
    out['editorial_stages']=[dict(stage=s,state=t,count=n) for s,t,n in db.execute('SELECT stage,state,count(*) FROM editorial_work GROUP BY stage,state ORDER BY stage,state')]
    out['longform_drafts']=db.execute('SELECT count(*) FROM longform_articles').fetchone()[0]
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON');out=sync(db)
    s=json.dumps(out,ensure_ascii=False,indent=2);a.report.write_text(s+'\n');print(s)
