#!/usr/bin/env python3
"""Find public-domain image candidates, preserving rights evidence and requiring visual review."""
import argparse,hashlib,io,json,re,sqlite3,time,urllib.request,urllib.parse,urllib.error
from pathlib import Path
from PIL import Image,ImageOps
from import_public_images import read
ROOT=Path(__file__).resolve().parents[1]
QUERIES={'universe':'cosmic microwave background WMAP NASA','earth':'early Earth formation NASA illustration','life':'stromatolites fossil','homo-sapiens':'Homo sapiens fossil skull Smithsonian','agriculture':'Neolithic farming ancient engraving','silk-roads':'Silk Road caravan historical painting','gutenberg-printing':'Gutenberg printing press historical engraving','un-founded':'United Nations charter signing 1945','web':'CERN World Wide Web first server','stone-tools':'Oldowan stone tools Smithsonian','athenian-democracy':'Athenian ostraka ancient Greece','atlantic-contact':'Christopher Columbus 1492 historical map','smallpox-eradication':'smallpox vaccination CDC photograph','controlled-fire':'prehistoric hearth archaeological excavation','magna-carta':'Magna Carta 1215 manuscript','periodic-table':'Mendeleev periodic table 1869','great-oxidation':'banded iron formation rock','jikji':'Jikji 1377 book','wright-flight':'Wright brothers first flight 1903','solar-system':'protoplanetary disk NASA illustration','haiti-independence':'Haitian declaration of independence 1804','penicillin':'Alexander Fleming penicillin laboratory'}
def schema(db):
    db.executescript("""CREATE TABLE IF NOT EXISTS image_discovery(topic TEXT PRIMARY KEY,title TEXT,state TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,last_error TEXT);
    CREATE TABLE IF NOT EXISTS image_candidates(topic TEXT NOT NULL,file_title TEXT NOT NULL,source_url TEXT NOT NULL,image_url TEXT NOT NULL,rights TEXT NOT NULL,metadata_json TEXT NOT NULL,local_file TEXT NOT NULL,sha256 TEXT NOT NULL,width INTEGER,height INTEGER,review_state TEXT NOT NULL DEFAULT 'needs_visual_review',PRIMARY KEY(topic,file_title));
    """)
def lookup(query):
    args={'action':'query','format':'json','formatversion':'2','generator':'search','gsrnamespace':'6','gsrsearch':query,'gsrlimit':'12','prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':'1200','maxlag':'5'}
    url='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(args)
    data=json.loads(read(url,{'commons.wikimedia.org'},5000000))
    if 'error' in data:raise RuntimeError(str(data['error']))
    return sorted(data.get('query',{}).get('pages',[]),key=lambda p:p.get('index',999))
def public_domain(info):
    md=info.get('extmetadata',{})
    def val(k):return str(md.get(k,{}).get('value','')).strip()
    return (val('LicenseShortName').lower()=='public domain' and val('Copyrighted').lower()=='false' and val('AttributionRequired').lower() in ('','false') and val('Restrictions').lower() in ('','none') and info.get('mime') in ('image/jpeg','image/png'))
def run(db,out,limit,seconds):
    deadline=time.monotonic()+seconds
    for topic,title,attempts in db.execute("SELECT topic,title,attempts FROM image_discovery WHERE state IN ('pending','retry') OR (state='no_verified_candidate' AND attempts<3) ORDER BY CASE WHEN topic LIKE 'Q%' THEN 1 ELSE 0 END,attempts,topic LIMIT ?",(limit,)).fetchall():
        if time.monotonic()>=deadline:break
        try:
            queries=[QUERIES.get(topic,'"'+title.replace('"','')+'"'),title+' historical image',title+' museum archive']
            pages=lookup(queries[min(attempts,2)])
            count=0
            for page in pages:
                if count>=3:break
                info=(page.get('imageinfo') or [{}])[0]
                if not public_domain(info):continue
                filename=page.get('title','')
                if db.execute('SELECT 1 FROM image_candidates WHERE topic=? AND file_title=?',(topic,filename)).fetchone():count+=1;continue
                try:
                    url=info.get('thumburl') or info['url'];data=read(url,{'upload.wikimedia.org','thumb.wikimedia.org'},20000000)
                    with Image.open(io.BytesIO(data)) as original:
                        if original.width*original.height>40000000:continue
                        im=ImageOps.exif_transpose(original).convert('RGB');im.thumbnail((1200,900))
                        if min(im.size)<180:continue
                        name=hashlib.sha256((topic+'\n'+filename).encode()).hexdigest()+'.webp'
                        path=out/'candidates'/name;path.parent.mkdir(parents=True,exist_ok=True)
                        im.save(path,'WEBP',quality=84)
                        sha=hashlib.sha256(path.read_bytes()).hexdigest()
                    with db:
                        db.execute("INSERT OR IGNORE INTO image_candidates(topic,file_title,source_url,image_url,rights,metadata_json,local_file,sha256,width,height) VALUES(?,?,?,?,?,?,?,?,?,?)",(topic,filename,info['descriptionurl'],url,'Public domain',json.dumps(info['extmetadata'],ensure_ascii=False),name,sha,im.width,im.height))
                    count+=1
                except (ValueError,OSError,KeyError):continue
            state='needs_visual_review' if count else 'no_verified_candidate'
            with db:db.execute("UPDATE image_discovery SET state=?,attempts=attempts+1,last_error=NULL WHERE topic=?",(state,topic))
            print('IMAGE_CANDIDATES',topic,count,flush=True)
            time.sleep(2)
        except Exception as e:
            with db:db.execute("UPDATE image_discovery SET state='retry',attempts=attempts+1,last_error=? WHERE topic=?",(str(e)[:300],topic))
            print('IMAGE_SEARCH_PAUSED',topic,type(e).__name__,flush=True);break
def main():
    p=argparse.ArgumentParser();p.add_argument('--revision',required=True,type=Path);p.add_argument('--catalogue',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--limit',type=int,default=1000);p.add_argument('--seconds',type=int,default=600);a=p.parse_args()
    if not 1<=a.limit<=1000 or not 1<=a.seconds<=1800:raise ValueError('Invalid batch')
    a.out.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(a.out/'images-six.sqlite') as db:
        schema(db)
        with sqlite3.connect(a.revision) as rev,sqlite3.connect(a.catalogue) as cat:
            with db:
                db.executemany("INSERT INTO image_discovery(topic,title,state) VALUES(?,?,?) ON CONFLICT(topic) DO UPDATE SET state='verified_existing' WHERE excluded.state='verified_existing'",[(t,n,'verified_existing' if s=='verified_existing' else 'pending') for t,n,s in rev.execute('SELECT topic,title,state FROM image_queue')])
                db.executemany("INSERT OR IGNORE INTO image_discovery(topic,title) VALUES(?,?)",cat.execute("SELECT qid,title FROM rewrite_enriched WHERE lang='en'"))
        run(db,a.out,a.limit,a.seconds)
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        report={'states':dict(db.execute('SELECT state,count(*) FROM image_discovery GROUP BY state')),'candidates':db.execute('SELECT count(*) FROM image_candidates').fetchone()[0]}
        (a.out/'image-coverage.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':main()
