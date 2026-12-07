#!/usr/bin/env python3
"""Rewrite every published article as a long-form review draft, preserving the original."""
import argparse,hashlib,json,re,sqlite3,time
from pathlib import Path
from local_author_six import generate_saved, LANGS
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);p.add_argument('--limit',type=int,default=1000);p.add_argument('--seconds',type=int,default=660);p.add_argument('--model',default='qwen2.5:3b');a=p.parse_args()
    if not 1<=a.limit<=1000 or not 1<=a.seconds<=1800:raise ValueError('Invalid batch')
    sources={}
    for filename in ('seed.json','original-articles.json','timeline-additions.json'):
        path=ROOT/'private'/filename
        if not path.exists():continue
        for r in json.loads(path.read_text()):
            if r.get('source'):sources.setdefault(r['topic'],set()).add(r['source'])
    deadline=time.monotonic()+a.seconds
    with sqlite3.connect(a.db) as d:
        d.execute("CREATE TABLE IF NOT EXISTS revision_engine_migrations (version INTEGER PRIMARY KEY)")
        d.execute("""CREATE TABLE IF NOT EXISTS article_sections(
        topic TEXT NOT NULL,lang TEXT NOT NULL,source_hash TEXT NOT NULL,section_no INTEGER NOT NULL,
        body TEXT NOT NULL,word_count INTEGER NOT NULL,created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(topic,lang,source_hash,section_no))""")
        with d:
            if not d.execute("SELECT 1 FROM revision_engine_migrations WHERE version=3").fetchone():
                d.execute("UPDATE revision_queue SET revision_state='pending' WHERE revision_state='needs_revision'")
                d.execute("INSERT INTO revision_engine_migrations VALUES(3)")
        rows=d.execute("SELECT topic,lang,title,original_body,source_sha256 FROM revision_queue WHERE revision_state IN ('pending','retry','in_progress') ORDER BY CASE revision_state WHEN 'in_progress' THEN 0 ELSE 1 END, CASE lang WHEN 'en' THEN 0 ELSE 1 END,topic,lang LIMIT ?",(a.limit,)).fetchall()
        for topic,lang,title,body,digest in rows:
            if time.monotonic()>=deadline:break
            if lang not in LANGS:raise ValueError('Unsupported language')
            evidence={'original_article':body,'source_references':sorted(sources.get(topic,[])),'source_sha256':digest,'note':'References are not fetched by this process; original text is the only supplied factual evidence.'}
            try:
                result,exhausted=generate_saved(d,topic,lang,digest,title,body,json.dumps(evidence,ensure_ascii=False),a.model,deadline)
                if not result and exhausted:state='needs_evidence'
                elif 1000<=len(result.split())<=3500 and len(re.findall(r'(?m)^## .+',result))>=3 and not re.search(r'https?://|<[^>]+>',result):
                    with d:
                        d.execute("INSERT INTO revised_articles VALUES(?,?,?,?,?,?,'needs_review') ON CONFLICT(topic,lang) DO UPDATE SET source_sha256=excluded.source_sha256,title=excluded.title,body=excluded.body,evidence_json=excluded.evidence_json,review_state='needs_review' WHERE revised_articles.source_sha256!=excluded.source_sha256",(topic,lang,digest,title,result,json.dumps(evidence,ensure_ascii=False)))
                    state='needs_review'
                else:state='needs_revision' if exhausted else 'in_progress'
                with d:d.execute("UPDATE revision_queue SET revision_state=? WHERE topic=? AND lang=?",(state,topic,lang))
                print('REVISION',topic,lang,state,'words',len(result.split()),'headings',len(re.findall(r'(?m)^## .+',result)),flush=True)
            except Exception as exc:
                with d:d.execute("UPDATE revision_queue SET revision_state='retry' WHERE topic=? AND lang=?",(topic,lang))
                print('REVISION_PAUSED',topic,lang,type(exc).__name__,flush=True);break
        assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        report={'topics':d.execute('SELECT count(*) FROM image_queue').fetchone()[0],'article_versions':d.execute('SELECT count(*) FROM revision_queue').fetchone()[0],'below_1000_words':d.execute('SELECT count(*) FROM revision_queue WHERE word_count<1000').fetchone()[0],'images':dict(d.execute('SELECT state,count(*) FROM image_queue GROUP BY state')),'revision_states':dict(d.execute('SELECT revision_state,count(*) FROM revision_queue GROUP BY revision_state')),'revised_drafts':d.execute('SELECT count(*) FROM revised_articles').fetchone()[0],'saved_sections':d.execute('SELECT count(*) FROM article_sections WHERE word_count>0').fetchone()[0],'partial_articles':d.execute('SELECT count(*) FROM (SELECT DISTINCT topic,lang FROM article_sections WHERE word_count>0)').fetchone()[0],'saved_words':d.execute('SELECT coalesce(sum(word_count),0) FROM article_sections').fetchone()[0]}
        (a.db.parent/'revision-coverage.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
