#!/usr/bin/env python3
"""Collect only Wikipedia title metadata; never publish or copy article prose."""
import argparse, json, sqlite3, urllib.request, urllib.parse, time, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
DDL = '''CREATE TABLE IF NOT EXISTS wiki_candidates (
 edition TEXT NOT NULL REFERENCES editions(code), pageid INTEGER NOT NULL,
 title TEXT NOT NULL, wikidata TEXT, seen TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(edition,pageid));
CREATE TABLE IF NOT EXISTS wiki_progress (
 edition TEXT PRIMARY KEY REFERENCES editions(code), continuation TEXT,
 complete INTEGER NOT NULL DEFAULT 0, pages INTEGER NOT NULL DEFAULT 0);'''
def api(url, params, agent):
    req=urllib.request.Request(url+'?'+urllib.parse.urlencode(dict(params,format='json',formatversion=2,maxlag=5)),headers={'User-Agent':agent,'Accept':'application/json'})
    with urllib.request.urlopen(req,timeout=30) as resp:
        data=json.load(resp)
    if 'error' in data: raise RuntimeError(str(data['error']))
    return data

def inventory(db, matrix):
    entries={}
    for group in matrix.values():
        if not isinstance(group,dict) or 'code' not in group: continue
        for site in group.get('site',[]):
            if site.get('code')=='wiki' and not any(k in site for k in ('closed','private','fishbowl')):
                url=site['url']; host=urllib.parse.urlsplit(url)
                if host.scheme=='https' and host.hostname and host.hostname.endswith('.wikipedia.org') and not host.username and not host.password and host.port is None and not host.path.strip('/'):
                    entries[group['code']]=url
    if not entries: raise ValueError('No eligible Wikipedia sites')
    with db:
        db.executemany("INSERT INTO editions(code,url,checked) VALUES(?,?,date('now')) ON CONFLICT(code) DO UPDATE SET url=excluded.url,checked=excluded.checked",entries.items())
    return len(entries)

def ingest(db, code, payload):
    if 'error' in payload: raise ValueError('API returned error')
    next_page=payload.get('continue'); query=payload.get('query', {})
    if not isinstance(query,dict) or ('pages' not in query and not next_page and payload.get('batchcomplete') is not True): raise ValueError('Invalid API response')
    pages=query.get('pages', [])
    if not isinstance(pages,list) or (next_page is not None and not isinstance(next_page,dict)): raise ValueError('Invalid page batch')
    records=[(code,p['pageid'],p['title'],p.get('pageprops',{}).get('wikibase_item')) for p in pages if p.get('ns')==0 and 'pageid' in p and not p.get('missing')]
    with db:
        db.executemany('INSERT INTO wiki_candidates(edition,pageid,title,wikidata) VALUES(?,?,?,?) ON CONFLICT(edition,pageid) DO UPDATE SET title=excluded.title,wikidata=excluded.wikidata,seen=CURRENT_TIMESTAMP',records)
        db.execute('INSERT INTO wiki_progress(edition,continuation,complete,pages) VALUES(?,?,?,?) ON CONFLICT(edition) DO UPDATE SET continuation=excluded.continuation,complete=excluded.complete,pages=(SELECT count(*) FROM wiki_candidates WHERE edition=excluded.edition)',(code,json.dumps(next_page) if next_page else None,int(not next_page),len(records)))
    return len(records)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=pathlib.Path,default=ROOT/'private/content.sqlite');p.add_argument('--agent',required=True);p.add_argument('--requests',type=int,default=5,choices=range(1,51));p.add_argument('--discover',action='store_true');p.add_argument('--edition');args=p.parse_args()
    if not args.agent.strip() or '(' not in args.agent: p.error('Provide an identifying agent with contact information')
    db=sqlite3.connect(args.db);db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA busy_timeout=5000');db.executescript((ROOT/'private/schema.sql').read_text());db.executescript(DDL)
    if args.discover:
        matrix=api('https://meta.wikimedia.org/w/api.php',{'action':'sitematrix'},args.agent)['sitematrix'];print('Discovered:',inventory(db,matrix));return
    for _ in range(args.requests):
        row=db.execute('SELECT e.code,e.url,p.continuation FROM editions e LEFT JOIN wiki_progress p ON e.code=p.edition WHERE coalesce(p.complete,0)=0 AND (? IS NULL OR e.code=?) ORDER BY coalesce(p.pages,0),e.code LIMIT 1',(args.edition,args.edition)).fetchone()
        if not row: break
        code,url,cont=row;params={'action':'query','generator':'allpages','gapnamespace':0,'gapfilterredir':'nonredirects','gaplimit':50,'prop':'pageprops','ppprop':'wikibase_item'};params.update(json.loads(cont) if cont else {})
        print(code,ingest(db,code,api(url+'/w/api.php',params,args.agent)));time.sleep(2)
    print('Title candidates:',db.execute('SELECT count(*) FROM wiki_candidates').fetchone()[0]);print('Completed metadata inventories:',db.execute('SELECT count(*) FROM wiki_progress WHERE complete=1').fetchone()[0]);print('No article prose published.')
if __name__=='__main__':main()
