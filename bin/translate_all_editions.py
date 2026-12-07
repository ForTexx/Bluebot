#!/usr/bin/env python3
"""All-edition translation queue; local models only, review drafts only."""
import argparse, hashlib, json, re, sqlite3, time
from collections import Counter
from pathlib import Path

def read(path, query):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True) as db:
        return db.execute(query).fetchall()

def plan(source, catalogue, out):
    editions={r[0] for r in read(catalogue,'SELECT code FROM editions')}
    published=set(read(source,"SELECT topic,lang FROM articles WHERE status='published'"))
    tasks=[]
    for topic,title,body,date,slug in read(source,"SELECT topic,title,body,date_label,slug FROM articles WHERE lang='en' AND status='published' ORDER BY topic"):
        digest=hashlib.sha256((title+'\n'+body+'\n'+date).encode()).hexdigest()
        if not re.fullmatch(r'[a-zA-Z0-9_-]+',topic):raise ValueError('Unsafe topic ID')
        for lang in sorted(editions|{l for t,l in published if t==topic}):
            if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',lang):raise ValueError('Unexpected edition code: '+lang)
            path=out/'drafts'/topic/(lang+'.json')
            state='published' if (topic,lang) in published else 'pending'
            if state=='pending' and path.exists():
                try:
                    record=json.loads(path.read_text())
                    if record.get('source_sha256')==digest and record.get('lang')==lang and record.get('state')=='needs_review':state='needs_review'
                except (ValueError,OSError):pass
            tasks.append(dict(topic=topic,title=title,body=body,date_label=date,slug=slug,lang=lang,source_sha256=digest,path=path,state=state))
    if not tasks:raise ValueError('No translation tasks')
    return tasks

def save_report(tasks,out):
    groups={}
    for t in tasks:groups.setdefault(t['lang'],Counter())[t['state']]+=1
    summary={'languages':len(groups),'topics':len({t['topic'] for t in tasks}),'tasks':len(tasks),'states':dict(sum(groups.values(),Counter())),'by_language':{k:dict(v) for k,v in sorted(groups.items())},'unreviewed_publication':False}
    tmp=out/'coverage.tmp';tmp.write_text(json.dumps(summary,ensure_ascii=False,indent=2));tmp.replace(out/'coverage.json')
    print(json.dumps({k:v for k,v in summary.items() if k!='by_language'}),flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True,type=Path);p.add_argument('--catalogue',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--limit',type=int,default=1000);p.add_argument('--seconds',type=int,default=600);p.add_argument('--plan-only',action='store_true');a=p.parse_args()
    if not 1<=a.limit<=1000 or not 1<=a.seconds<=3600:raise ValueError('Invalid batch')
    a.out.mkdir(parents=True,exist_ok=True)
    tasks=plan(a.db,a.catalogue,a.out);save_report(tasks,a.out)
    if a.plan_only:return
    import argostranslate.package as pkg
    import argostranslate.translate as tr
    from importlib.metadata import version
    pkg.update_package_index()
    available={m.to_code:m for m in pkg.get_available_packages() if m.from_code=='en'}
    installed={m.to_code for m in pkg.get_installed_packages() if m.from_code=='en'}
    for t in tasks:
        if t['state']=='pending' and t['lang'] not in available and t['lang'] not in installed:t['state']='no_direct_model'
    save_report(tasks,a.out)
    pending=sorted((t for t in tasks if t['state']=='pending'),key=lambda t:(t['lang'],t['topic']))[:a.limit]
    blocked=set();deadline=time.monotonic()+a.seconds
    for t in pending:
        if time.monotonic()>=deadline:break
        lang=t['lang']
        if lang in blocked:continue
        try:
            if lang not in installed:pkg.install_from_path(available[lang].download());installed.add(lang)
            def conv(s):
                if not s.strip():return s
                v=tr.translate(s,'en',lang).strip()
                if not v or (v==s and len(s.split())>12) or re.search(r'<[^>]+>',v):raise ValueError('Invalid translation')
                return v
            blocks=[]
            for b in re.split(r'\n\s*\n',t['body']):
                if b.strip():blocks.append(('## '+conv(b[3:]) if b.startswith('## ') else conv(b)).replace('\n',' '))
            body='\n\n'.join(blocks)
            if not body or not len(t['body'])*.2<=len(body)<=len(t['body'])*4:raise ValueError('Invalid body length')
            r={k:t[k] for k in ('topic','lang','source_sha256','slug')}
            r.update(title=conv(t['title']),date_label=conv(t['date_label']),body=body,source_lang='en',engine='Argos Translate '+version('argostranslate'),state='needs_review')
            path=t['path'];path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
            t['state']='needs_review'
            print('SAVED',t['topic'],lang,flush=True)
        except Exception as exc:
            print('RETRY',lang,type(exc).__name__,str(exc)[:200],flush=True);t['state']='retry';blocked.add(lang)
        save_report(tasks,a.out)
    save_report(tasks,a.out)
if __name__=='__main__':main()
