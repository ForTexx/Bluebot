#!/usr/bin/env python3
"""Report actual SQLite writes while a batch is running, not estimated completion."""
import argparse, base64, datetime, json, os, sqlite3, subprocess, time
from pathlib import Path

def snapshot(path):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=5) as d:
        d.execute('BEGIN')
        one=lambda q:d.execute(q).fetchone()[0]
        return dict(language_tasks=one('SELECT count(*) FROM local_author_queue'),
            states=dict(d.execute('SELECT state,count(*) FROM local_author_queue GROUP BY state')),
            fact_texts=one("SELECT count(*) FROM fact_inputs WHERE length(trim(body))>0"),
            longform_drafts=one('SELECT count(*) FROM longform_articles'),
            saved_sections=one('SELECT count(*) FROM article_sections WHERE word_count>0'),
            partial_articles=one('SELECT count(*) FROM (SELECT DISTINCT topic,lang FROM article_sections WHERE word_count>0)'),
            saved_words=one('SELECT coalesce(sum(word_count),0) FROM article_sections'),
            languages=['cs','sk','en','de','pl','uk'])

def publish(data):
    endpoint='repos/ForTexx/Bluebot/contents/progress/editorial-live.json'
    old=subprocess.run(['gh','api',endpoint+'?ref=main','--jq','.sha'],capture_output=True,text=True,timeout=15)
    payload=dict(message='Live SQLite editorial counts',branch='main',
        content=base64.b64encode(json.dumps(data,ensure_ascii=False).encode()).decode())
    if old.returncode==0:payload['sha']=old.stdout.strip()
    r=subprocess.run(['gh','api','--method','PUT',endpoint,'--input','-'],
        input=json.dumps(payload),text=True,capture_output=True,timeout=20)
    if r.returncode:raise RuntimeError('Dashboard update failed')
def main():
    p=argparse.ArgumentParser();p.add_argument('db',type=Path);p.add_argument('--once',action='store_true');p.add_argument('--finished',action='store_true');a=p.parse_args()
    while True:
        try:
            data=snapshot(a.db)
            data.update(run_id=int(os.environ['GITHUB_RUN_ID']),checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),live=not a.finished)
            publish(data)
            print('LIVE_SQLITE',json.dumps(data),flush=True)
        except Exception as e:
            print('LIVE_REPORT_RETRY',type(e).__name__,flush=True)
            if a.once:raise
        if a.once:return
        time.sleep(30)
if __name__=='__main__':main()
