#!/usr/bin/env python3
"""Resumable offline translation directly into SQLite; never publishes unreviewed content."""
import argparse, hashlib, json, re, sqlite3, time
from pathlib import Path
from collections import Counter
LANGS=('cs','sk','en','de','pl','uk')

SCHEMA="""
CREATE TABLE IF NOT EXISTS translations (
 topic TEXT NOT NULL, lang TEXT NOT NULL, slug TEXT NOT NULL,
 source_lang TEXT NOT NULL DEFAULT 'en', source_sha256 TEXT NOT NULL,
 title TEXT, body TEXT, date_label TEXT, engine TEXT,
 state TEXT NOT NULL CHECK(state IN ('published','pending','needs_review','no_direct_model','retry')),
 attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT,
 updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(topic,lang)
);
CREATE INDEX IF NOT EXISTS translations_state ON translations(state,lang,topic);
CREATE TABLE IF NOT EXISTS translation_sources(
 topic TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL, date_label TEXT NOT NULL, slug TEXT NOT NULL, sha256 TEXT NOT NULL
);
"""
def read(path, query):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True) as db:
        return db.execute(query).fetchall()
def connect(path):
    d=sqlite3.connect(path)
    d.execute('PRAGMA journal_mode=DELETE')
    d.execute('PRAGMA synchronous=FULL')
    d.execute('PRAGMA busy_timeout=10000')
    d.executescript(SCHEMA)
    return d

def prepare(d, source, catalogue):
    editions=set(LANGS)
    # The previous all-language artifact remains archived on GitHub; active SQLite is six-language only.
    with d:
        d.execute("DELETE FROM translations WHERE lang NOT IN (?,?,?,?,?,?)",LANGS)
    published={(r[0],r[1]):r[2:] for r in read(source,"SELECT topic,lang,slug,title,body,date_label FROM articles WHERE status='published'")}
    sources=read(source,"SELECT topic,title,body,date_label,slug FROM articles WHERE lang='en' AND status='published' ORDER BY topic")
    if not sources:raise ValueError('No published English source articles')
    published_topics={r[0] for r in sources}
    authored={}
    with sqlite3.connect(Path(catalogue).resolve().as_uri()+'?mode=ro',uri=True) as c:
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='longform_articles'").fetchone():
            for topic,lang,title,body,evidence in c.execute("SELECT topic_key,lang,title,body,evidence_json FROM longform_articles WHERE lang IN (?,?,?,?,?,?)",LANGS):
                if topic not in published_topics and title and body and len(body.split())>=700:
                    authored[(topic,lang)]=(title,body,evidence)
    for (topic,lang),(title,body,evidence) in sorted(authored.items()):
        if lang=='en':sources.append((topic,title,body,'',topic.lower()))
    with d:
        for topic,title,body,date,slug in sources:
            digest=hashlib.sha256((title+'\n'+body+'\n'+date).encode()).hexdigest()
            d.execute("INSERT INTO translation_sources VALUES(?,?,?,?,?,?) ON CONFLICT(topic) DO UPDATE SET title=excluded.title,body=excluded.body,date_label=excluded.date_label,slug=excluded.slug,sha256=excluded.sha256",(topic,title,body,date,slug,digest))
            for lang in sorted(editions):
                if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',lang):raise ValueError('Unexpected edition: '+lang)
                d.execute("INSERT INTO translations(topic,lang,slug,source_sha256,state) VALUES(?,?,?,?,'pending') ON CONFLICT(topic,lang) DO UPDATE SET slug=excluded.slug,source_sha256=excluded.source_sha256,title=NULL,body=NULL,date_label=NULL,engine=NULL,state='pending',attempts=0,last_error=NULL,updated=CURRENT_TIMESTAMP WHERE translations.source_sha256!=excluded.source_sha256",(topic,lang,slug,digest))
                if (topic,lang) in published:
                    pslug,ptitle,pbody,pdate=published[(topic,lang)]
                    d.execute("UPDATE translations SET slug=?,title=?,body=?,date_label=?,engine='published source',state='published',last_error=NULL WHERE topic=? AND lang=?",(pslug,ptitle,pbody,pdate,topic,lang))
                elif (topic,lang) in authored:
                    at,ab,ev=authored[(topic,lang)]
                    d.execute("UPDATE translations SET title=?,body=?,date_label=?,engine='editorial draft',state='needs_review',last_error=NULL WHERE topic=? AND lang=?",(at,ab,date,topic,lang))
                else:
                    d.execute("UPDATE translations SET state='needs_review',engine='previous published snapshot' WHERE topic=? AND lang=? AND state='published'",(topic,lang))

def migrate(d, folder):
    count=0
    with d:
        for p in (folder/'drafts').glob('*/*.json'):
            try:
                r=json.loads(p.read_text(encoding='utf-8'))
                if r['state']!='needs_review' or not all(isinstance(r[k],str) and r[k].strip() for k in ('title','body','date_label','engine','topic','lang','source_sha256')):continue
                cur=d.execute("UPDATE translations SET title=?,body=?,date_label=?,engine=?,state='needs_review',last_error=NULL,updated=CURRENT_TIMESTAMP WHERE topic=? AND lang=? AND source_sha256=? AND state IN ('pending','retry','no_direct_model')",(r['title'],r['body'],r['date_label'],r['engine'],r['topic'],r['lang'],r['source_sha256']))
                count+=cur.rowcount
            except (OSError,ValueError,KeyError,TypeError):continue
    print('MIGRATED_LEGACY_DRAFTS',count,flush=True)

def report(d,out):
    groups={}
    for lang,state,n in d.execute("SELECT lang,state,count(*) FROM translations GROUP BY lang,state"):groups.setdefault(lang,Counter())[state]=n
    summary={'languages':len(groups),'topics':d.execute('SELECT count(*) FROM translation_sources').fetchone()[0],'tasks':sum(sum(v.values()) for v in groups.values()),'states':dict(sum(groups.values(),Counter())),'by_language':{k:dict(v) for k,v in sorted(groups.items())},'unreviewed_publication':False}
    tmp=out/'coverage.tmp';tmp.write_text(json.dumps(summary,ensure_ascii=False,indent=2));tmp.replace(out/'coverage.json')
    print(json.dumps({k:v for k,v in summary.items() if k!='by_language'}),flush=True)

def translate_batch(d,limit,seconds):
    if not d.execute("SELECT 1 FROM translations WHERE state IN ('pending','retry','no_direct_model') LIMIT 1").fetchone():
        print('NO_PENDING_TRANSLATIONS',flush=True);return
    import argostranslate.package as pkg
    import argostranslate.translate as tr
    from importlib.metadata import version
    pkg.update_package_index()
    available={m.to_code:m for m in pkg.get_available_packages() if m.from_code=='en'}
    installed={m.to_code for m in pkg.get_installed_packages() if m.from_code=='en'}
    with d:
        for (lang,) in d.execute("SELECT DISTINCT lang FROM translations WHERE state IN ('pending','retry','no_direct_model')").fetchall():
            state='pending' if lang in available or lang in installed else 'no_direct_model'
            d.execute("UPDATE translations SET state=? WHERE lang=? AND state IN ('pending','retry','no_direct_model')",(state,lang))
    # Lowest attempt count first; then languages and topics. Each finished draft commits atomically.
    pending=d.execute("""SELECT t.topic,t.lang,t.source_sha256,s.title,s.body,s.date_label
 FROM translations t JOIN translation_sources s USING(topic) WHERE t.state='pending'
 ORDER BY t.attempts,t.lang,t.topic LIMIT ?""",(limit,)).fetchall()
    blocked=set();deadline=time.monotonic()+seconds
    for topic,lang,digest,title,body,date in pending:
        if time.monotonic()>=deadline:break
        if lang in blocked:continue
        try:
            if lang not in installed:pkg.install_from_path(available[lang].download());installed.add(lang)
            def conv(s):
                if not s.strip():return s
                v=tr.translate(s,'en',lang).strip()
                if not v or (v==s and len(s.split())>12) or re.search(r'<[^>]+>',v):raise ValueError('Invalid translation')
                return v
            blocks=[]
            for b in re.split(r'\n\s*\n',body):
                if b.strip():blocks.append(('## '+conv(b[3:]) if b.startswith('## ') else conv(b)).replace('\n',' '))
            result='\n\n'.join(blocks)
            if not result or not len(body)*.2<=len(result)<=len(body)*4:raise ValueError('Invalid body length')
            new_title,new_date=conv(title),conv(date)
            with d:
                d.execute("UPDATE translations SET title=?,body=?,date_label=?,engine=?,state='needs_review',attempts=attempts+1,last_error=NULL,updated=CURRENT_TIMESTAMP WHERE topic=? AND lang=? AND source_sha256=? AND state='pending'",(new_title,result,new_date,'Argos Translate '+version('argostranslate'),topic,lang,digest))
            print('SAVED_SQLITE',topic,lang,flush=True)
        except Exception as exc:
            with d:
                d.execute("UPDATE translations SET state='retry',attempts=attempts+1,last_error=?,updated=CURRENT_TIMESTAMP WHERE topic=? AND lang=? AND source_sha256=? AND state='pending'",(str(exc)[:500],topic,lang,digest))
            print('RETRY',lang,type(exc).__name__,str(exc)[:200],flush=True);blocked.add(lang)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True,type=Path);p.add_argument('--catalogue',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--limit',type=int,default=1000);p.add_argument('--seconds',type=int,default=600);p.add_argument('--plan-only',action='store_true');a=p.parse_args()
    if not 1<=a.limit<=1000 or not 1<=a.seconds<=3600:raise ValueError('Invalid batch')
    a.out.mkdir(parents=True,exist_ok=True)
    target=a.out/'translations.sqlite'
    if target.resolve() in (a.db.resolve(),a.catalogue.resolve()):raise ValueError('Translation database must be separate')
    with connect(target) as d:
        prepare(d,a.db,a.catalogue);migrate(d,a.out)
        try:
            if not a.plan_only:translate_batch(d,a.limit,a.seconds)
        finally:
            assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert not d.execute("SELECT 1 FROM translations WHERE state IN ('published','needs_review') AND (title IS NULL OR body IS NULL) LIMIT 1").fetchone()
            report(d,a.out)
if __name__=='__main__':main()
