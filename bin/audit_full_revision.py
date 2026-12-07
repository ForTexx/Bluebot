#!/usr/bin/env python3
"""Audit every existing published article and queue a full six-language revision."""
import argparse,hashlib,json,re,sqlite3
from pathlib import Path
LANGS=('cs','sk','en','de','pl','uk')
def words(s):return len(re.findall(r"\b[\w]+(?:[-’'][\w]+)*\b",s,re.UNICODE))
def audit(source,output,manifest,provenance,assets):
    m=json.loads(Path(manifest).read_text());p=json.loads(Path(provenance).read_text())
    with sqlite3.connect(Path(source).resolve().as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(output) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS revision_queue(topic TEXT,lang TEXT,title TEXT,original_body TEXT,source_sha256 TEXT,word_count INTEGER,heading_count INTEGER,revision_state TEXT,PRIMARY KEY(topic,lang));
        CREATE TABLE IF NOT EXISTS image_queue(topic TEXT PRIMARY KEY,title TEXT,state TEXT,verified_file TEXT,source TEXT,rights TEXT);
        CREATE TABLE IF NOT EXISTS revised_articles(topic TEXT,lang TEXT,source_sha256 TEXT,title TEXT,body TEXT,evidence_json TEXT,review_state TEXT,PRIMARY KEY(topic,lang));
        """)
        rows=src.execute("SELECT topic,lang,title,body FROM articles WHERE status='published' ORDER BY topic,lang").fetchall()
        with db:
            for topic,lang,title,body in rows:
                if lang not in LANGS:continue
                digest=hashlib.sha256((title+'\n'+body).encode()).hexdigest()
                db.execute("""INSERT INTO revision_queue VALUES(?,?,?,?,?,?,?,'pending') ON CONFLICT(topic,lang) DO UPDATE SET title=excluded.title,original_body=excluded.original_body,source_sha256=excluded.source_sha256,word_count=excluded.word_count,heading_count=excluded.heading_count,revision_state='pending' WHERE revision_queue.source_sha256!=excluded.source_sha256""",(topic,lang,title,body,digest,words(body),len(re.findall(r'(?m)^## ',body))))
                if lang!='en':continue
                im=m.get(topic,{});pr=p.get(topic,{});name=im.get('file','')
                verified=False
                if re.fullmatch(r'[a-z0-9-]+\.webp',name):
                    path=Path(assets)/name
                    verified=(path.is_file() and pr.get('rights') in ('Public domain','Met Open Access public domain') and bool(pr.get('source')) and pr.get('sha256')==hashlib.sha256(path.read_bytes()).hexdigest() and set(im.get('captions',{}))==set(LANGS))
                db.execute("""INSERT INTO image_queue VALUES(?,?,?,?,?,?) ON CONFLICT(topic) DO UPDATE SET title=excluded.title,state=excluded.state,verified_file=excluded.verified_file,source=excluded.source,rights=excluded.rights""",(topic,title,'verified_existing' if verified else 'needs_image',name if verified else None,pr.get('source') if verified else None,pr.get('rights') if verified else None))
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        return {'topics':db.execute('SELECT count(*) FROM image_queue').fetchone()[0],'article_versions':db.execute('SELECT count(*) FROM revision_queue').fetchone()[0],'below_1000_words':db.execute('SELECT count(*) FROM revision_queue WHERE word_count<1000').fetchone()[0],'images':dict(db.execute('SELECT state,count(*) FROM image_queue GROUP BY state')),'revision_states':dict(db.execute('SELECT revision_state,count(*) FROM revision_queue GROUP BY revision_state'))}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--out',required=True,type=Path);p.add_argument('--manifest',required=True);p.add_argument('--provenance',required=True);p.add_argument('--assets',required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    r=audit(a.source,a.out/'revision-six.sqlite',a.manifest,a.provenance,a.assets)
    (a.out/'revision-coverage.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
