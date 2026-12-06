"""Track every imported title and generate review-only original fact paragraphs from a local Wikidata dump."""
import argparse,bz2,gzip,json,re,sqlite3
from pathlib import Path
from editorial_drafts import DDL,LANGS,T,facts
from wiki_inventory import DDL as WIKI_DDL
ROOT=Path(__file__).resolve().parents[1]
REL={
'P31':['Typ: {v}.','Typ: {v}.','Type: {v}.','Typ: {v}.','Typ: {v}.','Тип: {v}.'],
'P279':['Nadřazený pojem: {v}.','Nadradený pojem: {v}.','Broader concept: {v}.','Pojęcie nadrzędne: {v}.','Übergeordneter Begriff: {v}.','Ширше поняття: {v}.'],
'P17':['Země: {v}.','Krajina: {v}.','Country: {v}.','Kraj: {v}.','Land: {v}.','Країна: {v}.'],
'P131':['Správní území: {v}.','Správne územie: {v}.','Administrative area: {v}.','Obszar administracyjny: {v}.','Verwaltungsgebiet: {v}.','Адміністративна територія: {v}.'],
'P50':['Autor: {v}.','Autor: {v}.','Author: {v}.','Autor: {v}.','Autor: {v}.','Автор: {v}.'],
'P106':['Povolání: {v}.','Povolanie: {v}.','Occupation: {v}.','Zawód: {v}.','Beruf: {v}.','Професія: {v}.'],
'P361':['Součást: {v}.','Súčasť: {v}.','Part of: {v}.','Część: {v}.','Teil von: {v}.','Частина: {v}.'],
'P170':['Tvůrce: {v}.','Tvorca: {v}.','Creator: {v}.','Twórca: {v}.','Schöpfer: {v}.','Творець: {v}.']}
PREFIX=['O tématu „{n}“ jsou evidovány následující údaje.','O téme „{n}“ sú evidované nasledujúce údaje.','The following facts are recorded for {n}.','Dla tematu „{n}” odnotowano następujące dane.','Zu „{n}“ sind folgende Angaben erfasst.','Для теми «{n}» зафіксовано такі відомості.']
SQL="""CREATE TABLE IF NOT EXISTS rewrite_pages(edition TEXT,pageid INTEGER,topic_key TEXT NOT NULL,PRIMARY KEY(edition,pageid));
CREATE TABLE IF NOT EXISTS rewrite_tasks(topic_key TEXT,lang TEXT,state TEXT NOT NULL,PRIMARY KEY(topic_key,lang));
CREATE TABLE IF NOT EXISTS rewrite_facts(qid TEXT PRIMARY KEY,labels TEXT NOT NULL,years TEXT NOT NULL,relations TEXT NOT NULL,revision INTEGER);
CREATE TABLE IF NOT EXISTS rewrite_labels(qid TEXT PRIMARY KEY,labels TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rewrite_enriched(qid TEXT,lang TEXT,title TEXT NOT NULL,body TEXT NOT NULL,year INTEGER,source_url TEXT NOT NULL,evidence TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'needs_review',PRIMARY KEY(qid,lang));
CREATE INDEX IF NOT EXISTS rewrite_task_state ON rewrite_tasks(state,topic_key);
CREATE INDEX IF NOT EXISTS rewrite_page_topic ON rewrite_pages(topic_key);"""
def install(db):
    db.executescript(DDL);db.executescript(SQL)
def labels(e):
    return {l:e.get('labels',{}).get(l,{}).get('value') for l in LANGS if e.get('labels',{}).get(l,{}).get('value')}
def relations(e):
    out={}
    for p in REL:
        ss=[s for s in e.get('claims',{}).get(p,[]) if s.get('rank')!='deprecated']
        if any(s.get('rank')=='preferred' for s in ss):ss=[s for s in ss if s.get('rank')=='preferred']
        ids=set()
        for s in ss:
            v=s.get('mainsnak',{}).get('datavalue',{}).get('value',{})
            if not s.get('qualifiers') and isinstance(v,dict) and re.fullmatch(r'Q[1-9]\d*',str(v.get('id',''))):ids.add(v['id'])
        if 0<len(ids)<=4:out[p]=sorted(ids)
    return out
def queue(db):
    install(db)
    with db:
        db.execute("""INSERT INTO rewrite_pages SELECT edition,pageid,CASE WHEN wikidata IS NOT NULL AND wikidata GLOB 'Q[1-9]*' AND substr(wikidata,2) NOT GLOB '*[^0-9]*' THEN wikidata ELSE 'page:'||edition||':'||pageid END FROM wiki_candidates WHERE 1 ON CONFLICT(edition,pageid) DO UPDATE SET topic_key=excluded.topic_key""")
        db.executemany("INSERT OR IGNORE INTO rewrite_tasks SELECT DISTINCT topic_key,?,CASE WHEN topic_key LIKE 'page:%' THEN 'needs_identity' ELSE 'needs_facts' END FROM rewrite_pages",[(l,) for l in LANGS])
        db.execute("""UPDATE rewrite_tasks SET state=CASE WHEN EXISTS(SELECT 1 FROM rewrite_enriched e WHERE e.qid=topic_key AND e.lang=rewrite_tasks.lang) OR EXISTS(SELECT 1 FROM editorial_drafts d WHERE d.qid=topic_key AND d.lang=rewrite_tasks.lang) THEN 'needs_review' WHEN EXISTS(SELECT 1 FROM editorial_drafts d WHERE d.qid=topic_key) OR EXISTS(SELECT 1 FROM rewrite_enriched e WHERE e.qid=topic_key) THEN 'needs_translation_or_facts' ELSE state END WHERE state NOT IN ('approved','published')""")
    assert db.execute('SELECT count(*) FROM rewrite_pages').fetchone()[0]==db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]
def stream(path):
    opener=bz2.open if str(path).endswith('.bz2') else gzip.open if str(path).endswith('.gz') else open
    with opener(path,'rt',encoding='utf-8') as f:
        for line in f:
            line=line.strip().rstrip(',')
            if line and line not in ('[',']'):yield json.loads(line)
def paragraph(db,qid,names,years,rels,rev):
    first=next((p for p in ('P585','P571','P580','P569','P577') if p in years),None)
    rows=[]
    for i,lang in enumerate(LANGS):
        name=names.get(lang)
        if not name:continue
        parts=[];used={}
        for p,year in years.items():
            parts.append(T[lang][p].format(name=name,year=str(abs(year))+(' '+T[lang]['bce'] if year<0 else '')))
        for p,ids in rels.items():
            ls=[]
            for rid in ids:
                r=db.execute('SELECT labels FROM rewrite_labels WHERE qid=?',(rid,)).fetchone()
                if r:
                    label=json.loads(r[0]).get(lang)
                    if label:ls.append((rid,label))
            if len(ls)==len(ids):
                parts.append(REL[p][i].format(v=', '.join(v for _,v in ls)));used[p]=ids
        if not parts:continue
        rows.append((qid,lang,name,PREFIX[i].format(n=name)+' '+' '.join(parts),years.get(first),'https://www.wikidata.org/wiki/'+qid,json.dumps(dict(years=years,relations=used,revision=rev),ensure_ascii=False)))
    return rows
def from_dump(db,path):
    queue(db)
    wanted={r[0] for r in db.execute("SELECT DISTINCT topic_key FROM rewrite_pages WHERE topic_key LIKE 'Q%'")}
    for e in stream(path):
        q=e.get('id')
        if q not in wanted:continue
        db.execute('INSERT OR REPLACE INTO rewrite_facts VALUES(?,?,?,?,?)',(q,json.dumps(labels(e),ensure_ascii=False),json.dumps(facts(e)),json.dumps(relations(e)),e.get('lastrevid')))
        wanted.remove(q)
        if len(wanted)%500==0:db.commit()
        if not wanted:break
    db.commit()
    needed=set()
    for (r,) in db.execute('SELECT relations FROM rewrite_facts'):
        for ids in json.loads(r).values():needed.update(ids)
    needed.difference_update(r[0] for r in db.execute('SELECT qid FROM rewrite_labels'))
    if needed:
        for e in stream(path):
            q=e.get('id')
            if q not in needed:continue
            db.execute('INSERT OR REPLACE INTO rewrite_labels VALUES(?,?)',(q,json.dumps(labels(e),ensure_ascii=False)));needed.remove(q)
            if len(needed)%500==0:db.commit()
            if not needed:break
    db.commit()
    for q,n,y,r,v in db.execute('SELECT * FROM rewrite_facts'):
        db.executemany('INSERT OR IGNORE INTO rewrite_enriched(qid,lang,title,body,year,source_url,evidence) VALUES(?,?,?,?,?,?,?)',paragraph(db,q,json.loads(n),json.loads(y),json.loads(r),v))
    db.commit();queue(db)
def report(db):
    return dict(imported_titles=db.execute('SELECT count(*) FROM rewrite_pages').fetchone()[0],unique_topic_keys=db.execute('SELECT count(DISTINCT topic_key) FROM rewrite_pages').fetchone()[0],language_tasks=db.execute('SELECT count(*) FROM rewrite_tasks').fetchone()[0],states=dict(db.execute('SELECT state,count(*) FROM rewrite_tasks GROUP BY state')),date_drafts=db.execute('SELECT count(*) FROM editorial_drafts').fetchone()[0],enriched_drafts=db.execute('SELECT count(*) FROM rewrite_enriched').fetchone()[0],published=db.execute("SELECT count(*) FROM articles WHERE status='published'").fetchone()[0])
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--dump',type=Path);p.add_argument('--report',type=Path);a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON');db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(WIKI_DDL)
        queue(db)
        if a.dump:from_dump(db,a.dump)
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        result=report(db);s=json.dumps(result,ensure_ascii=False,indent=2);print(s)
        if a.report:a.report.write_text(s+'\n',encoding='utf-8')
if __name__=='__main__':main()
