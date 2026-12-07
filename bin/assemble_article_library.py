#!/usr/bin/env python3
"""Merge factual, editorial, image and taxonomy checkpoints into one review library."""
import argparse,sqlite3,json,hashlib,datetime,shutil
from pathlib import Path
LANGS=('cs','sk','en','de','pl','uk')
def attach(d,name,p):
    d.execute('ATTACH DATABASE ? AS '+name,(p.resolve().as_uri()+'?mode=ro',))
    assert d.execute('PRAGMA '+name+'.integrity_check').fetchone()[0]=='ok'
def main():
    p=argparse.ArgumentParser()
    for name in ('facts','author','images','taxonomy','out'):p.add_argument('--'+name,required=True,type=Path)
    p.add_argument('--translations',type=Path)
    p.add_argument('--image-dir',required=True,type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    target=a.out/'article-library.sqlite'
    if target.exists():raise ValueError('Refusing to overwrite existing database')
    with sqlite3.connect(target,uri=True) as d:
        for name in ('facts','author','images','taxonomy'):attach(d,name,getattr(a,name))
        if a.translations:attach(d,'translated',a.translations)
        d.executescript("""
        CREATE TABLE topics(topic TEXT PRIMARY KEY,year INTEGER,period TEXT NOT NULL,category TEXT NOT NULL,date_state TEXT NOT NULL,category_state TEXT NOT NULL,image_state TEXT NOT NULL);
        CREATE TABLE articles(topic TEXT NOT NULL REFERENCES topics(topic),lang TEXT NOT NULL CHECK(lang IN ('cs','sk','en','de','pl','uk')),title TEXT,body TEXT,fact_body TEXT,evidence TEXT,source_url TEXT,word_count INTEGER NOT NULL DEFAULT 0,state TEXT NOT NULL,PRIMARY KEY(topic,lang));
        CREATE TABLE image_candidates(topic TEXT NOT NULL REFERENCES topics(topic),file_title TEXT NOT NULL,source_url TEXT NOT NULL,rights TEXT NOT NULL,local_file TEXT NOT NULL,sha256 TEXT NOT NULL,review_state TEXT NOT NULL,PRIMARY KEY(topic,file_title));
        CREATE INDEX articles_state ON articles(state,lang);
        CREATE INDEX topics_date ON topics(year,topic);
        CREATE INDEX topics_category ON topics(category);
        """)
        d.execute('PRAGMA foreign_keys=ON')
        with d:
            d.execute("""INSERT INTO topics SELECT q.topic,t.year,coalesce(t.period,'undated'),coalesce(c.category,'unclassified'),coalesce(t.state,'needs_date_evidence'),coalesce(c.state,'needs_category_evidence'),coalesce(i.state,'pending') FROM (SELECT DISTINCT topic FROM facts.work_queue) q LEFT JOIN taxonomy.timeline_queue t ON t.topic=q.topic LEFT JOIN taxonomy.category_queue c ON c.topic=q.topic LEFT JOIN images.image_discovery i ON i.topic=q.topic""")
            d.execute("""INSERT INTO articles(topic,lang,title,body,fact_body,evidence,source_url,state)
            SELECT q.topic,q.lang,f.title,NULL,f.body,f.evidence,f.source_url,CASE WHEN f.topic IS NULL THEN 'needs_evidence' ELSE 'needs_expansion' END FROM facts.work_queue q LEFT JOIN facts.fact_articles f ON f.topic=q.topic AND f.lang=q.lang""")
            # A source change must not revive stale sections.
            for topic,lang,body in d.execute("""SELECT s.topic,s.lang,group_concat(s.body,char(10)||char(10)) FROM (SELECT * FROM author.article_sections ORDER BY topic,lang,section_no) s JOIN author.fact_inputs f ON f.topic_key=s.topic AND f.lang=s.lang AND f.source_hash=s.source_hash JOIN facts.fact_articles current ON current.topic=s.topic AND current.lang=s.lang AND current.body=f.body AND current.evidence=f.evidence WHERE s.word_count>0 GROUP BY s.topic,s.lang""").fetchall():
                d.execute("UPDATE articles SET body=?,word_count=?,state='article_draft' WHERE topic=? AND lang=?",(body,len(body.split()),topic,lang))
            for topic,lang,title,body in d.execute("SELECT a.topic_key,a.lang,a.title,a.body FROM author.longform_articles a JOIN author.fact_inputs f ON f.topic_key=a.topic_key AND f.lang=a.lang JOIN facts.fact_articles current ON current.topic=a.topic_key AND current.lang=a.lang AND current.body=f.body AND current.evidence=f.evidence WHERE json_valid(a.evidence_json) AND json_extract(a.evidence_json,'$.source_hash')=f.source_hash").fetchall():
                if len(body.split())>=1000 and body.count('## ')>=3:
                    d.execute("UPDATE articles SET title=?,body=?,word_count=?,state='ready_for_review' WHERE topic=? AND lang=?",(title,body,len(body.split()),topic,lang))
            if a.translations:
                for topic,lang,title,body,original_title,original_body,original_date,digest in d.execute("""SELECT t.topic,t.lang,t.title,t.body,s.title,s.body,s.date_label,t.source_sha256 FROM translated.translations t JOIN translated.translation_sources s USING(topic) WHERE t.state='needs_review' AND t.lang<>'en' AND t.source_sha256=s.sha256 AND t.title IS NOT NULL AND t.body IS NOT NULL""").fetchall():
                    original=d.execute("SELECT title,body,state FROM articles WHERE topic=? AND lang='en'",(topic,)).fetchone()
                    if not original or original[2]!='ready_for_review' or original[:2]!=(original_title,original_body):continue
                    if hashlib.sha256((original_title+'\n'+original_body+'\n'+original_date).encode()).hexdigest()!=digest:continue
                    if len(body.split())<600 or body.count('## ')<3:continue
                    d.execute("UPDATE articles SET title=?,body=?,word_count=?,state='translation_needs_review' WHERE topic=? AND lang=? AND state<>'ready_for_review'",(title,body,len(body.split()),topic,lang))
            for row in d.execute("SELECT topic,file_title,source_url,rights,local_file,sha256,review_state FROM images.image_candidates WHERE rights='Public domain'").fetchall():
                topic,title,url,rights,filename,digest,state=row
                file=a.image_dir/filename
                if Path(filename).name!=filename or not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=digest:continue
                if not d.execute('SELECT 1 FROM topics WHERE topic=?',(topic,)).fetchone():continue
                # Preserve candidate status; never infer visual approval from license metadata.
                d.execute('INSERT INTO image_candidates VALUES(?,?,?,?,?,?,?)',(topic,title,url,rights,filename,digest,'needs_visual_review'))
                if d.execute('SELECT 1 FROM articles WHERE topic=? AND body IS NOT NULL LIMIT 1',(topic,)).fetchone():
                    dest=a.out/'candidates'/filename
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(file,dest)
        assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not d.execute('PRAGMA foreign_key_check').fetchall()
        counts=dict(d.execute('SELECT state,count(*) FROM articles GROUP BY state'))
        report={'checked_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'topics':d.execute('SELECT count(*) FROM topics').fetchone()[0],'language_tasks':sum(counts.values()),'states':counts,'fact_texts':d.execute('SELECT count(*) FROM articles WHERE fact_body IS NOT NULL').fetchone()[0],'saved_article_texts':d.execute('SELECT count(*) FROM articles WHERE body IS NOT NULL').fetchone()[0],'candidate_images':d.execute('SELECT count(*) FROM image_candidates').fetchone()[0],'topics_with_candidate':d.execute('SELECT count(DISTINCT topic) FROM image_candidates').fetchone()[0],'articles_with_candidate':d.execute('SELECT count(*) FROM articles a WHERE a.body IS NOT NULL AND EXISTS(SELECT 1 FROM image_candidates i WHERE i.topic=a.topic)').fetchone()[0],'six_language_draft_topics':d.execute("SELECT count(*) FROM (SELECT topic FROM articles WHERE state IN ('ready_for_review','translation_needs_review') GROUP BY topic HAVING count(*)=6)").fetchone()[0],'articles_with_verified_image':0,'published_articles':0}
        (a.out/'library-progress.json').write_text(json.dumps(report,indent=2)+'\n')
        print('ARTICLE_LIBRARY',json.dumps(report))
if __name__=='__main__':main()
