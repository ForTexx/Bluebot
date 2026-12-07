"""Generate additional review-only multilingual paragraphs from cached, attested facts.
No network access, no invented translations. Record original-language names in evidence.
Never replace existing editorial text.
"""
import argparse,json,sqlite3
from pathlib import Path
from all_articles import LANGS,T,REL,PREFIX,queue,report
PRIORITY=('en','cs','sk','pl','de','uk')
LANG_TAG={
'cs':'původní název','sk':'pôvodný názov','en':'original label',
'pl':'nazwa oryginalna','de':'Originalbezeichnung','uk':'оригінальна назва'}
def title_for(db,qid,names,lang):
    name=names.get(lang)
    if name:return name,None
    rows=db.execute('SELECT DISTINCT title FROM wiki_candidates WHERE wikidata=? AND edition=? ORDER BY title LIMIT 2',(qid,lang)).fetchall()
    if len(rows)==1 and rows[0][0].strip():return rows[0][0],None
    for src in PRIORITY:
        if names.get(src):return names[src],src
    # A linked Wikipedia title is an attested original name, not a translation.
    # Choose only editions with an unambiguous title for the same QID.
    other=db.execute("""SELECT edition,min(title) FROM wiki_candidates
        WHERE wikidata=? AND length(trim(title))>0 GROUP BY edition
        HAVING count(DISTINCT title)=1
        ORDER BY CASE WHEN edition='en' THEN 0 ELSE 1 END,edition LIMIT 1""",(qid,)).fetchone()
    if other:return other[1],other[0]
    return None,None
def localized(name,src,lang):
    return name if not src else f'{name} ({LANG_TAG[lang]}: {src})'
def run(db):
    queue(db)
    db.execute('CREATE INDEX IF NOT EXISTS wiki_candidates_qid_edition ON wiki_candidates(wikidata,edition)')
    existing={(q,l) for q,l in db.execute('SELECT qid,lang FROM rewrite_enriched')}
    previous=len(existing);added=0
    with db:
        for q,n,y,r,v in db.execute('SELECT * FROM rewrite_facts'):
            names,years,relations=json.loads(n),json.loads(y),json.loads(r)
            first=next((p for p in ('P585','P571','P580','P569','P577') if p in years),None)
            for i,lang in enumerate(LANGS):
                if (q,lang) in existing:continue
                name,src=title_for(db,q,names,lang)
                if not name:continue
                fallback={}
                if src:fallback['title']=src
                shown=localized(name,src,lang)
                parts=[T[lang][p].format(name=shown,year=str(abs(year))+(' '+T[lang]['bce'] if year<0 else '')) for p,year in years.items()]
                used={}
                for p,ids in relations.items():
                    if p not in REL:continue
                    ls=[];sources={}
                    for rid in ids:
                        row=db.execute('SELECT labels FROM rewrite_labels WHERE qid=?',(rid,)).fetchone()
                        if not row:continue
                        label,source=title_for(db,rid,json.loads(row[0]),lang)
                        if label:
                            ls.append(localized(label,source,lang))
                            if source:sources[rid]=source
                    if len(ls)==len(ids):
                        parts.append(REL[p][i].format(v=', '.join(ls)));used[p]=ids
                        if sources:fallback[p]=sources
                if not parts:continue
                evidence=dict(years=years,relations=used,revision=v,localization_fallback=fallback,cached_synthesis=True)
                body=PREFIX[i].format(n=shown)+' '+' '.join(parts)
                cur=db.execute('INSERT OR IGNORE INTO rewrite_enriched(qid,lang,title,body,year,source_url,evidence) VALUES(?,?,?,?,?,?,?)',(q,lang,name,body,years.get(first),'https://www.wikidata.org/wiki/'+q,json.dumps(evidence,ensure_ascii=False)))
                added+=cur.rowcount
    queue(db)
    assert db.execute('SELECT count(*) FROM rewrite_enriched').fetchone()[0]==previous+added
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    print('CACHED_DRAFTS_ADDED',added,flush=True)
    print(json.dumps(report(db),ensure_ascii=False))
    return added
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON');run(db)
