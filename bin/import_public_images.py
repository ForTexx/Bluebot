"""Import only explicitly reviewed topic/image pairs with verified rights."""
import json,io,time,urllib.request,urllib.parse,urllib.error,hashlib,re,sqlite3
from pathlib import Path
from PIL import Image,ImageOps
ROOT=Path(__file__).resolve().parents[1]
LANGS={'cs','sk','en','pl','de','uk'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def read(url,hosts,maximum):
    p=urllib.parse.urlsplit(url)
    if p.scheme!='https' or p.hostname not in hosts or p.username or p.password:raise ValueError('Untrusted URL')
    req=urllib.request.Request(url,headers={'User-Agent':'myBlueBot/2.0 (https://mybluebot.com; educational encyclopedia)'})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as r:
        data=r.read(maximum+1)
        if len(data)>maximum:raise ValueError('Response too large')
        return data
def lookup(c):
    if c['provider']=='met':
        url='https://collectionapi.metmuseum.org/public/collection/v1/objects/'+str(c['id'])
        obj=json.loads(read(url,{'collectionapi.metmuseum.org'},2000000))
        if obj.get('objectID')!=c['id'] or obj.get('isPublicDomain') is not True or c['match'].lower() not in obj.get('title','').lower():raise ValueError('Met rights or subject not confirmed')
        return obj.get('primaryImageSmall') or obj['primaryImage'],{'images.metmuseum.org'},'Met Open Access public domain',obj['objectURL']
    if c['provider']!='commons':raise ValueError('Unknown provider')
    args={'action':'query','format':'json','formatversion':'2','titles':'File:'+c['file'],'prop':'imageinfo','iiprop':'url|extmetadata|mime','iiurlwidth':'1200'}
    url='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(args)
    page=json.loads(read(url,{'commons.wikimedia.org'},2000000))['query']['pages'][0]
    if page.get('title')!='File:'+c['match'] or page.get('missing'):raise ValueError('Subject identity mismatch')
    info=page['imageinfo'][0];md=info['extmetadata']
    def val(k):return str(md.get(k,{}).get('value','')).strip()
    rights=val('LicenseShortName')
    if rights not in c['rights'] or val('AttributionRequired').lower() not in ('','false') or val('Restrictions').lower() not in ('','none') or val('Copyrighted').lower() not in ('false',''):raise ValueError('Rights or restrictions not accepted: '+rights)
    if rights=='CC0' and 'creativecommons.org/publicdomain/zero/' not in val('LicenseUrl'):raise ValueError('CC0 not confirmed')
    if rights=='Public domain' and val('Copyrighted').lower()!='false':raise ValueError('Public domain not confirmed')
    if info.get('mime') not in ('image/jpeg','image/png'):raise ValueError('Unsupported image type')
    return info.get('thumburl') or info['url'],{'upload.wikimedia.org','thumb.wikimedia.org'},rights,info['descriptionurl']
def main():
    dst=ROOT/'public/assets/history';dst.mkdir(parents=True,exist_ok=True)
    priv=ROOT/'private';provenance=priv/'image-provenance.json';manifest=priv/'article-images.json'
    candidates=json.loads((priv/'image-candidates.json').read_text())
    old=json.loads(provenance.read_text()) if provenance.is_file() else {}
    records={};public={};errors={}
    with sqlite3.connect(priv/'render-snapshot.sqlite') as db:
        topics={r[0] for r in db.execute("SELECT DISTINCT topic FROM articles WHERE status='published'")}
    for topic,options in candidates.items():
        if not re.fullmatch(r'[a-z0-9-]+',topic) or topic not in topics:raise ValueError('Invalid topic')
        path=dst/(topic+'.webp')
        options=options if isinstance(options,list) else [options]
        if len(options)>5:raise ValueError('Image fallback budget exceeded')
        failures=[]
        for c in options:
            if set(c['captions'])!=LANGS or not all(isinstance(v,str) and v.strip() for v in c['captions'].values()):raise ValueError('Invalid captions')
            fingerprint=hashlib.sha256(json.dumps(c,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            try:
                prev=old.get(topic,{})
                if path.is_file() and prev.get('candidate_sha256')==fingerprint and prev.get('sha256')==hashlib.sha256(path.read_bytes()).hexdigest():
                    record=prev
                else:
                    image,hosts,rights,source=lookup(c)
                    data=read(image,hosts,20000000)
                    with Image.open(io.BytesIO(data)) as original:
                        if original.width*original.height>40000000:raise ValueError('Image too large')
                        im=ImageOps.exif_transpose(original).convert('RGB');im.thumbnail((1200,900))
                        if min(im.size)<180:raise ValueError('Image too small')
                        temp=path.with_suffix('.tmp')
                        im.save(temp,'WEBP',quality=84);temp.replace(path)
                    record={'source':source,'image':image,'rights':rights,'kind':c['kind'],'width':im.width,'height':im.height,'candidate_sha256':fingerprint,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
                    time.sleep(2)
                records[topic]=record
                public[topic]={'file':path.name,'width':record['width'],'height':record['height'],'captions':c['captions']}
                print('IMAGE_APPROVED',topic,record['rights'],flush=True)
                break
            except Exception as exc:
                failures.append(str(exc))
                print('IMAGE_FALLBACK',topic,str(exc),flush=True)
                if isinstance(exc,urllib.error.HTTPError) and exc.code in (429,503):
                    break
        if topic not in public:
            errors[topic]=failures
            path.unlink(missing_ok=True)
    for path in dst.glob('*.webp'):
        if path.stem not in public:path.unlink()
    provenance.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
    manifest.write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'approved':len(public),'skipped':errors,'topics_without_images':len(topics-set(public))},ensure_ascii=False))
    if not public:raise RuntimeError('No verified images; preserve existing production')
if __name__=='__main__':main()
