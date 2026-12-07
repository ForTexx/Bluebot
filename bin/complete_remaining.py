"""Recover missing identities and broaden fact coverage without inventing content."""
import argparse,collections,json,re,sqlite3,time,urllib.error
from pathlib import Path
from all_articles import queue,labels,relations,facts,REL,LANGS,report
from bulk_fact_drafts import get_entities,generate,TemporaryServiceError
from cached_fact_drafts import run as cached
from wiki_inventory import api
import bulk_fact_drafts
EXTRA={
'P27':['Státní příslušnost: {v}.','Štátna príslušnosť: {v}.','Citizenship: {v}.','Obywatelstwo: {v}.','Staatsangehörigkeit: {v}.','Громадянство: {v}.'],
'P19':['Místo narození: {v}.','Miesto narodenia: {v}.','Place of birth: {v}.','Miejsce urodzenia: {v}.','Geburtsort: {v}.','Місце народження: {v}.'],
'P20':['Místo úmrtí: {v}.','Miesto úmrtia: {v}.','Place of death: {v}.','Miejsce śmierci: {v}.','Sterbeort: {v}.','Місце смерті: {v}.'],
'P136':['Žánr: {v}.','Žáner: {v}.','Genre: {v}.','Gatunek: {v}.','Genre: {v}.','Жанр: {v}.'],
'P171':['Nadřazený taxon: {v}.','Nadradený taxón: {v}.','Parent taxon: {v}.','Takson nadrzędny: {v}.','Übergeordnetes Taxon: {v}.','Батьківський таксон: {v}.'],
'P105':['Taxonomická úroveň: {v}.','Taxonomická úroveň: {v}.','Taxonomic rank: {v}.','Ranga taksonomiczna: {v}.','Taxonomischer Rang: {v}.','Таксономічний ранг: {v}.'],
'P495':['Země původu: {v}.','Krajina pôvodu: {v}.','Country of origin: {v}.','Kraj pochodzenia: {v}.','Herkunftsland: {v}.','Країна походження: {v}.'],
'P57':['Režie: {v}.','Réžia: {v}.','Director: {v}.','Reżyseria: {v}.','Regie: {v}.','Режисер: {v}.'],
'P86':['Skladatel: {v}.','Skladateľ: {v}.','Composer: {v}.','Kompozytor: {v}.','Komponist: {v}.','Композитор: {v}.'],
'P178':['Vývojář: {v}.','Vývojár: {v}.','Developer: {v}.','Twórca oprogramowania: {v}.','Entwickler: {v}.','Розробник: {v}.'],
'P407':['Jazyk díla: {v}.','Jazyk diela: {v}.','Language of work: {v}.','Język utworu: {v}.','Sprache des Werks: {v}.','Мова твору: {v}.'],
'P101':['Obor: {v}.','Odbor: {v}.','Field of work: {v}.','Dziedzina: {v}.','Fachgebiet: {v}.','Галузь діяльності: {v}.'],
'P276':['Umístění: {v}.','Umiestnenie: {v}.','Location: {v}.','Lokalizacja: {v}.','Ort: {v}.','Розташування: {v}.'],
'P641':['Sport: {v}.','Šport: {v}.','Sport: {v}.','Dyscyplina sportu: {v}.','Sportart: {v}.','Вид спорту: {v}.']}
REL.update(EXTRA)

class BatchBudgetReached(TemporaryServiceError):
    pass

class RequestBudget:
    """Shared bounded budget for identity, entity, and label calls, including retries."""
    def __init__(self, maximum=40, seconds=240, loader=api):
        self.maximum=maximum;self.deadline=time.monotonic()+seconds
        self.calls=0;self.loader=loader
    def __call__(self,url,params,agent):
        if self.calls>=self.maximum or time.monotonic()>=self.deadline:
            raise BatchBudgetReached('Local request/time budget reached; checkpoint saved')
        self.calls+=1
        return self.loader(url,params,agent)
def recover(db,agent,limit=80,loader=api,pause=3):
    db.execute("CREATE TABLE IF NOT EXISTS identity_checks(edition TEXT,pageid INTEGER,result TEXT,PRIMARY KEY(edition,pageid))")
    rows=db.execute("""SELECT c.edition,c.pageid,e.url FROM wiki_candidates c JOIN editions e ON e.code=c.edition LEFT JOIN identity_checks k ON k.edition=c.edition AND k.pageid=c.pageid WHERE (c.wikidata IS NULL OR c.wikidata='') AND k.pageid IS NULL ORDER BY c.edition,c.pageid LIMIT ?""",(limit,)).fetchall()
    groups=collections.defaultdict(list)
    for ed,pid,url in rows:groups[(ed,url)].append(pid)
    recovered=0
    for (ed,url),ids in groups.items():
        if not re.fullmatch(r'https://[a-z0-9-]+\.wikipedia\.org',url):continue
        for start in range(0,len(ids),30):
            batch=ids[start:start+30]
            data=loader(url+'/w/api.php',{'action':'query','pageids':'|'.join(map(str,batch)),'prop':'pageprops','ppprop':'wikibase_item'},agent)
            with db:
                for p in data.get('query',{}).get('pages',[]):
                    pid=p.get('pageid')
                    if pid not in batch:continue
                    q=p.get('pageprops',{}).get('wikibase_item')
                    if isinstance(q,str) and re.fullmatch(r'Q[1-9]\d*',q):
                        db.execute('UPDATE wiki_candidates SET wikidata=? WHERE edition=? AND pageid=? AND (wikidata IS NULL OR wikidata=?)',(q,ed,pid,''))
                        result='resolved';recovered+=1
                    else:result='not_linked'
                    db.execute('INSERT OR REPLACE INTO identity_checks VALUES(?,?,?)',(ed,pid,result))
            if pause:time.sleep(pause)
    # Obsolete unresolved tasks are removed only if they never held text.
    queue(db)
    with db:
        db.execute("""DELETE FROM rewrite_tasks WHERE topic_key LIKE 'page:%' AND state='needs_identity' AND NOT EXISTS(SELECT 1 FROM rewrite_pages p WHERE p.topic_key=rewrite_tasks.topic_key)""")
    print('IDENTITIES_RECOVERED',recovered,flush=True)
    return recovered
def broaden(db,agent,limit=300):
    db.execute("CREATE TABLE IF NOT EXISTS broaden_checked(qid TEXT PRIMARY KEY)")
    ids=[q for (q,) in db.execute("""SELECT DISTINCT f.qid FROM rewrite_facts f JOIN rewrite_tasks t ON t.topic_key=f.qid LEFT JOIN broaden_checked b ON b.qid=f.qid WHERE t.state IN ('needs_facts','needs_translation_or_facts') AND b.qid IS NULL ORDER BY f.qid LIMIT ?""",(limit,))]
    received=0
    for start in range(0,len(ids),20):
        batch=ids[start:start+20];entities=get_entities(batch,agent)
        with db:
            for q in batch:
                e=entities.get(q,{})
                if e.get('id')!=q or 'missing' in e:continue
                names,years,old=db.execute('SELECT labels,years,relations FROM rewrite_facts WHERE qid=?',(q,)).fetchone()
                nr=json.loads(old);nr.update(relations(e))
                nn=json.loads(names);nn.update(labels(e))
                ny=json.loads(years);ny.update(facts(e))
                db.execute('UPDATE rewrite_facts SET labels=?,years=?,relations=?,revision=? WHERE qid=?',(json.dumps(nn,ensure_ascii=False),json.dumps(ny),json.dumps(nr),e.get('lastrevid'),q))
                db.execute('INSERT OR IGNORE INTO broaden_checked VALUES(?)',(q,))
                received+=1
        time.sleep(3)
    print('BROADENED_ENTITIES',received,flush=True)
    return received
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--agent',required=True);a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        db.execute('PRAGMA foreign_keys=ON');queue(db)
        status='batch_finished'
        budget=RequestBudget()
        bulk_fact_drafts.api=budget
        try:
            recover(db,a.agent,limit=40,loader=budget)
            broaden(db,a.agent,limit=100)
            generate(db,a.agent,100)
        except BatchBudgetReached as e:
            print('LOCAL_BUDGET_PAUSE',str(e),flush=True);status='budget_paused'
        except (TemporaryServiceError,urllib.error.HTTPError,urllib.error.URLError,TimeoutError) as e:
            if isinstance(e,urllib.error.HTTPError) and e.code not in (429,502,503,504):raise
            print('EXTERNAL_PAUSE',str(e),flush=True);status='paused_external_service'
        except RuntimeError as e:
            if 'maxlag' not in str(e):raise
            print('EXTERNAL_PAUSE',str(e),flush=True);status='paused_external_service'
        finally:
            print('API_REQUESTS',budget.calls,flush=True)
            cached(db)
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        print(json.dumps(report(db),ensure_ascii=False))
        (a.db.parent/'completion-status.txt').write_text(status+'\n')
