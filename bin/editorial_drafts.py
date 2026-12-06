"""Build original short draft sentences from structured Wikidata dates, never Wikipedia prose."""
import sqlite3, json, re, argparse, time
from pathlib import Path
from wiki_inventory import api

def fetch_with_backoff(url, params, agent):
    for delay in (15, 30, 60, 120):
        try: return api(url, params, agent)
        except RuntimeError as err:
            if 'maxlag' not in str(err): raise
            print('Wikidata replica lag: pausing for',delay,'seconds',flush=True)
            time.sleep(delay)
    return api(url, params, agent)

LANGS=['cs','sk','en','pl','de','uk']
T={
'cs':{'P585':'U tématu „{name}“ je uveden rok {year}.','P571':'Vznik tématu „{name}“ je datován do roku {year}.','P580':'Začátek je datován do roku {year}.','P582':'Konec je datován do roku {year}.','P569':'Rok narození je {year}.','P570':'Rok úmrtí je {year}.','P577':'Vydání je datováno do roku {year}.','bce':'př. n. l.'},
'sk':{'P585':'Pri téme „{name}“ sa uvádza rok {year}.','P571':'Vznik témy „{name}“ je datovaný do roku {year}.','P580':'Začiatok je datovaný do roku {year}.','P582':'Koniec je datovaný do roku {year}.','P569':'Rok narodenia je {year}.','P570':'Rok úmrtia je {year}.','P577':'Vydanie je datované do roku {year}.','bce':'pred n. l.'},
'en':{'P585':'The recorded year for {name} is {year}.','P571':'The origin of {name} is dated to {year}.','P580':'The recorded start year is {year}.','P582':'The recorded end year is {year}.','P569':'The recorded birth year is {year}.','P570':'The recorded year of death is {year}.','P577':'The publication year is {year}.','bce':'BCE'},
'pl':{'P585':'Z tematem „{name}” związany jest rok {year}.','P571':'Powstanie obiektu „{name}” datuje się na rok {year}.','P580':'Początek datuje się na rok {year}.','P582':'Koniec datuje się na rok {year}.','P569':'Rok urodzenia to {year}.','P570':'Rok śmierci to {year}.','P577':'Rok publikacji to {year}.','bce':'p.n.e.'},
'de':{'P585':'Für „{name}“ ist das Jahr {year} angegeben.','P571':'Die Entstehung von „{name}“ wird auf {year} datiert.','P580':'Der Beginn wird auf {year} datiert.','P582':'Das Ende wird auf {year} datiert.','P569':'Das Geburtsjahr ist {year}.','P570':'Das Todesjahr ist {year}.','P577':'Das Veröffentlichungsjahr ist {year}.','bce':'v. Chr.'},
'uk':{'P585':'З темою «{name}» пов’язаний рік {year}.','P571':'Виникнення «{name}» датують роком {year}.','P580':'Початок датують роком {year}.','P582':'Кінець датують роком {year}.','P569':'Рік народження — {year}.','P570':'Рік смерті — {year}.','P577':'Рік публікації — {year}.','bce':'до н. е.'}}
PROPS=['P585','P571','P580','P582','P569','P570','P577']
DDL="""CREATE TABLE IF NOT EXISTS editorial_drafts(qid TEXT,lang TEXT,title TEXT NOT NULL,body TEXT NOT NULL,year INTEGER,year_property TEXT,source_url TEXT NOT NULL,facts_json TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'needs_review',PRIMARY KEY(qid,lang)); CREATE TABLE IF NOT EXISTS editorial_queue(qid TEXT PRIMARY KEY,state TEXT NOT NULL);"""
def facts(entity):
    out={}
    for prop in PROPS:
        statements=[s for s in entity.get('claims',{}).get(prop,[]) if s.get('rank')!='deprecated']
        if any(s.get('rank')=='preferred' for s in statements): statements=[s for s in statements if s.get('rank')=='preferred']
        years=set()
        for s in statements:
            v=s.get('mainsnak',{}).get('datavalue',{}).get('value',{})
            if not isinstance(v,dict) or v.get('precision',0)<9 or not str(v.get('calendarmodel','')).endswith('/Q1985727') or s.get('qualifiers'): continue
            match=re.match(r'^([+-]\d+)-',v.get('time',''))
            if match:
                y=int(match.group(1))
                if y and abs(y)<10000000000: years.add(y)
        if len(years)==1:out[prop]=years.pop()
    return out

def draft(entity):
    fs=facts(entity); qid=entity.get('id','')
    if not fs or not re.fullmatch(r'Q[1-9]\d*',qid):return []
    first=next((p for p in ['P585','P571','P580','P569','P577'] if p in fs),None)
    rows=[]
    for lang in LANGS:
        name=entity.get('labels',{}).get(lang,{}).get('value')
        if not name:continue
        sentences=[T[lang][p].format(name=name,year=str(abs(y))+(' '+T[lang]['bce'] if y<0 else '')) for p,y in fs.items()]
        rows.append((qid,lang,name,' '.join(sentences),fs.get(first),first,'https://www.wikidata.org/wiki/'+qid,json.dumps({'years':fs,'revision':entity.get('lastrevid')},ensure_ascii=False)))
    return rows

def save(db, entity):
    rows=draft(entity)
    with db:
        db.executemany("INSERT INTO editorial_drafts(qid,lang,title,body,year,year_property,source_url,facts_json) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(qid,lang) DO NOTHING",rows)
        db.execute("INSERT INTO editorial_queue(qid,state) VALUES(?,?) ON CONFLICT(qid) DO UPDATE SET state=excluded.state",(entity['id'],'drafted' if rows else 'insufficient_dates'))
    return len(rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('--db',required=True,type=Path);p.add_argument('--agent',required=True);p.add_argument('--limit',type=int,default=200,choices=range(1,501));a=p.parse_args()
    db=sqlite3.connect(a.db);db.executescript(DDL)
    ids=[r[0] for r in db.execute("SELECT DISTINCT wikidata FROM wiki_candidates WHERE wikidata IS NOT NULL AND wikidata NOT IN (SELECT qid FROM editorial_queue) ORDER BY wikidata LIMIT ?",(a.limit,)) if re.fullmatch(r'Q[1-9]\d*',r[0])]
    for i in range(0,len(ids),20):
        data=fetch_with_backoff('https://www.wikidata.org/w/api.php',{'action':'wbgetentities','ids':'|'.join(ids[i:i+20]),'props':'labels|claims|info','languages':'|'.join(LANGS)},a.agent)
        for qid,entity in data.get('entities',{}).items():
            if 'missing' not in entity and entity.get('id')==qid:save(db,entity)
        time.sleep(2)
    print('DRAFT_TOTAL=',db.execute('SELECT count(*) FROM editorial_drafts').fetchone()[0])
    for row in db.execute('SELECT lang,count(*) FROM editorial_drafts GROUP BY lang ORDER BY lang'):print(*row)
    print('Published articles unchanged; all generated drafts require independent review.')
if __name__=='__main__':main()
