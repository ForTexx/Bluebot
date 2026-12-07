#!/usr/bin/env python3
"""Build a public-only, searchable static edition from an editorial SQLite snapshot."""
import argparse, html, json, re, shutil, sqlite3
from pathlib import Path
from urllib.parse import quote
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
LABELS={
'cs':['Dějiny světa','Od vzniku vesmíru po současnost','Hledat články','Časová osa','Kategorie','Předchozí','Další','Přečíst článek','Pozastavit','Pokračovat','Ukončit','Rychlost','Hlas není dostupný.','Nenalezeno'],
'sk':['Dejiny sveta','Od vzniku vesmíru po súčasnosť','Hľadať články','Časová os','Kategórie','Predchádzajúci','Ďalší','Prečítať článok','Pozastaviť','Pokračovať','Ukončiť','Rýchlosť','Hlas nie je dostupný.','Nenájdené'],
'en':['World history','From the birth of the universe to the present','Search articles','Timeline','Categories','Previous','Next','Read article','Pause','Resume','Stop','Speed','Voice unavailable.','Not found'],
'de':['Weltgeschichte','Von der Entstehung des Universums bis heute','Artikel suchen','Zeitleiste','Kategorien','Zurück','Weiter','Artikel vorlesen','Pause','Fortsetzen','Beenden','Tempo','Stimme nicht verfügbar.','Nicht gefunden'],
'pl':['Historia świata','Od powstania wszechświata do współczesności','Szukaj artykułów','Oś czasu','Kategorie','Poprzedni','Następny','Przeczytaj artykuł','Wstrzymaj','Wznów','Zakończ','Prędkość','Głos niedostępny.','Nie znaleziono'],
'uk':['Історія світу','Від виникнення Всесвіту до сьогодення','Пошук статей','Хронологія','Категорії','Попередня','Наступна','Прочитати статтю','Пауза','Продовжити','Зупинити','Швидкість','Голос недоступний.','Не знайдено']}
def e(s): return html.escape(str(s),quote=True)
def segment(s):
    if not s or s in ('.','..') or any(c in s for c in '/\\\x00'): raise ValueError('Unsafe path segment')
    return quote(s,safe='-_.~')
def route(r): return '/'+segment(r['lang'])+'/clanky/'+segment(r['slug'])+'/'
def build(dbpath, out, base):
    out=Path(out).resolve()
    if out.exists(): raise ValueError('Output must not exist; use a fresh directory')
    if not re.fullmatch(r'https://[A-Za-z0-9.-]+(?::\d+)?',base): raise ValueError('HTTPS origin required')
    with sqlite3.connect(Path(dbpath).resolve().as_uri()+'?mode=ro',uri=True) as db:
        db.row_factory=sqlite3.Row
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Invalid snapshot')
        rows=[dict(r) for r in db.execute("SELECT a.lang,a.slug,a.title,a.topic,a.date_label,a.body,a.updated,t.category,t.period,t.start_year,t.end_year FROM articles a JOIN topics t ON a.topic=t.id WHERE a.status='published' ORDER BY t.start_year,t.end_year,t.id,a.lang")]
    if not rows: raise ValueError('No published articles')
    langs=defaultdict(list); topics=defaultdict(list); urls=[]
    for r in rows:
        segment(r['lang']); segment(r['slug']); langs[r['lang']].append(r); topics[r['topic']].append(r)
    out.mkdir(parents=True)
    (out/'assets').mkdir()
    for name in ['style.css','voice.js']:
        shutil.copyfile(ROOT/'public/assets'/name,out/'assets'/name)
    shutil.copyfile(ROOT/'deploy/static-search.js',out/'assets/search.js')
    (out/'assets/history').mkdir()
    image_map=json.loads((ROOT/'private/article-images.json').read_text())
    provenance=json.loads((ROOT/'private/image-provenance.json').read_text())
    def write(path, content):
        f=out.joinpath(*[p for p in path.strip('/').split('/') if p])
        if path.endswith('/'): f=f/'index.html'
        f.parent.mkdir(parents=True,exist_ok=True)
        if f.exists(): raise ValueError('Duplicate output: '+path)
        f.write_text(content,encoding='utf-8')
    def page(lang,title,body,path,alts,desc=None,script=''):
        description=desc or LABELS.get(lang,LABELS['en'])[1]
        links=''.join('<a hreflang="'+e(l)+'" href="'+e(u)+'">'+e(l.upper() if l!='uk' else 'UA')+'</a>' for l,u in sorted(alts.items()))
        alternate=''.join('<link rel="alternate" hreflang="'+e(l)+'" href="'+e(base+u)+'">' for l,u in sorted(alts.items()))
        markup='<!doctype html><html lang="'+e(lang)+'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+e(title)+' | myBlueBot</title><meta name="description" content="'+e(description)+'"><link rel="canonical" href="'+e(base+path)+'">'+alternate+'<link rel="stylesheet" href="/assets/style.css">'+script+'</head><body><header class="bar"><a class="brand" href="/'+e(segment(lang))+'/">myBlueBot<span>.</span></a><nav aria-label="Languages">'+links+'</nav></header><main>'+body+'</main></body></html>'
        write(path,markup); urls.append(base+path)
    def event(r): return '<a class="event" href="'+e(route(r))+'"><span class="date">'+e(r['date_label'])+'</span><span><strong>'+e(r['title'])+'</strong></span><span aria-hidden="true">↗</span></a>'
    homes={l:'/'+segment(l)+'/' for l in langs}
    extra=json.loads((ROOT/'private/category-expansion.json').read_text())
    cats_basic=['space','life','civil','culture','science']
    cat_trans={
      'cs':['Vesmír a Země','Vývoj života','Civilizace','Kultura','Věda a vynálezy'],
      'sk':['Vesmír a Zem','Vývoj života','Civilizácie','Kultúra','Veda a vynálezy'],
      'en':['Space and Earth','Evolution of life','Civilizations','Culture','Science and inventions'],
      'de':['Weltraum und Erde','Evolution des Lebens','Zivilisationen','Kultur','Wissenschaft und Erfindungen'],
      'pl':['Kosmos i Ziemia','Ewolucja życia','Cywilizacje','Kultura','Nauka i wynalazki'],
      'uk':['Космос і Земля','Еволюція життя','Цивілізації','Культура','Наука й винаходи']}
    for lang,articles in sorted(langs.items()):
        t=LABELS.get(lang,LABELS['en']); prefix=homes[lang]; categories=defaultdict(list)
        for r in articles:
            cat=next((k for k,v in extra.items() if r['topic'] in v.get('topics',[])),r['category'])
            categories[cat].append(r)
        def label(cat):
            if cat in extra:return extra[cat].get('labels',{}).get(lang,extra[cat].get('labels',{}).get('en',cat))
            return cat_trans.get(lang,cat_trans['en'])[cats_basic.index(cat)] if cat in cats_basic else cat
        chips='<nav class="chips">'+''.join('<a href="'+prefix+'category/'+segment(k)+'/">'+e(label(k))+'</a>' for k in sorted(categories))+'</nav>'
        hero='<section class="hero"><h1>'+e(t[0])+'</h1><p>'+e(t[1])+'</p><div class="search"><input id="article-search" type="search" aria-label="'+e(t[2])+'" placeholder="'+e(t[2])+'"></div><p id="search-status" role="status" hidden>'+e(t[13])+'</p></section>'
        page(lang,t[0],hero+chips+'<h2>'+e(t[3])+'</h2><section class="timeline" id="results">'+''.join(map(event,articles))+'</section>',prefix,homes,script='<script defer src="/assets/search.js"></script>')
        write(prefix+'search.json',json.dumps([{'url':route(r),'title':r['title'],'date':r['date_label'],'text':r['body']} for r in articles],ensure_ascii=False))
        for cat,members in sorted(categories.items()):
            page(lang,label(cat),'<h1>'+e(label(cat))+'</h1>'+chips+'<section class="timeline">'+''.join(map(event,members))+'</section>',prefix+'category/'+segment(cat)+'/',{lang:prefix+'category/'+segment(cat)+'/'})
        for i,r in enumerate(articles):
            controls='<div class="voice" hidden data-unavailable="'+e(t[12])+'">'+''.join('<button id="'+k+'">'+e(t[j])+'</button>' for k,j in [('read',7),('pause',8),('resume',9),('stop',10)])+'<label>'+e(t[11])+' <select id="speed"><option>0.8</option><option selected>1</option><option>1.2</option></select></label><p role="status" id="voice-status"></p></div>'
            paragraphs=[]
            for para in re.split(r'\n\s*\n',r['body']):
                if para.startswith('## '): paragraphs.append('<h2>'+e(para[3:])+'</h2>')
                elif para.strip(): paragraphs.append('<p>'+e(para)+'</p>')
            img=''; im=image_map.get(r['topic'],{})
            # Only explicitly mapped, locally stored images with existing provenance.
            filename=im.get('file',''); alt=im.get('captions',{}).get(lang)
            if alt and re.fullmatch(r'[a-z0-9-]+\.webp',filename) and r['topic'] in provenance:
                src=ROOT/'public/assets/history'/filename
                if src.is_file():
                    dest=out/'assets/history'/filename
                    if not dest.exists(): shutil.copyfile(src,dest)
                    img='<figure class="article-image"><img src="/assets/history/'+e(filename)+'" alt="'+e(alt)+'" loading="lazy" decoding="async"><figcaption>'+e(alt)+'</figcaption></figure>'
            nav='<nav class="article-nav">'+''.join('<a href="'+e(route(articles[j]))+'">'+e(t[n])+' · '+e(articles[j]['title'])+'</a>' for j,n in [(i-1,5),(i+1,6)] if 0<=j<len(articles))+'</nav>'
            page(lang,r['title'],'<article id="article"><p class="date">'+e(r['date_label'])+'</p><h1>'+e(r['title'])+'</h1>'+img+controls+'<div id="body">'+''.join(paragraphs)+'</div></article>'+nav,route(r),{x['lang']:route(x) for x in topics[r['topic']]},re.sub(r'\s+',' ',r['body'])[:155],'<script defer src="/assets/voice.js"></script>')
    default='cs' if 'cs' in langs else sorted(langs)[0]
    write('/','<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="0;url='+homes[default]+'"><title>myBlueBot</title></head><body><a href="'+homes[default]+'">myBlueBot</a></body></html>')
    write('/404.html','<!doctype html><meta charset="utf-8"><title>404 | myBlueBot</title><a href="/">myBlueBot</a>')
    for i in range(0,len(urls),50000):
        write('/sitemap-'+str(i//50000)+'.xml','<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<url><loc>'+e(u)+'</loc></url>' for u in urls[i:i+50000])+'</urlset>')
    write('/sitemap.xml','<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+''.join('<sitemap><loc>'+base+'/sitemap-'+str(i//50000)+'.xml</loc></sitemap>' for i in range(0,len(urls),50000))+'</sitemapindex>')
    write('/robots.txt','User-agent: *\nAllow: /\nSitemap: '+base+'/sitemap.xml\n')
    write('/_headers','/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n  Content-Security-Policy: default-src \'self\'; img-src \'self\'; style-src \'self\'; script-src \'self\'; object-src \'none\'; frame-ancestors \'none\'\n')
    write('/coverage.json',json.dumps({'published_articles':len(rows),'topics':len(topics),'languages':{l:len(v) for l,v in langs.items()}},ensure_ascii=False,indent=2))
    files=sum(x.is_file() for x in out.rglob('*'))
    if files>20000 or any(x.stat().st_size>25*1024*1024 for x in out.rglob('*') if x.is_file()):raise ValueError('Cloudflare Pages Free capacity exceeded; shard or migrate, do not truncate.')
    print('Exported',len(rows),'articles in',len(langs),'languages;',files,'files')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',default=str(ROOT/'private/render-snapshot.sqlite'));p.add_argument('--out',default='dist');p.add_argument('--base',default='https://mybluebot.com')
    a=p.parse_args();build(a.db,a.out,a.base.rstrip('/'))
