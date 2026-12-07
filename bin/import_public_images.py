"""Download selected, verified Met Open Access public-domain images.
No remote tracking or hotlinks at runtime. Reject unverified images.
"""
import json,io,time,urllib.request,urllib.parse,hashlib
from pathlib import Path
from PIL import Image,ImageOps
ROOT=Path(__file__).resolve().parents[1]
ITEMS={'writing':327385,'athenian-democracy':247152,'silk-roads':73207,'agriculture':248461}
def read(url,hosts,maximum):
    def validate(u):
        p=urllib.parse.urlsplit(u)
        if p.scheme!='https' or p.hostname not in hosts or p.username or p.password:raise ValueError('Untrusted URL')
    validate(url)
    req=urllib.request.Request(url,headers={'User-Agent':'myBlueBot/2.0 (https://mybluebot.com; educational encyclopedia)'})
    with urllib.request.urlopen(req,timeout=35) as r:
        validate(r.geturl())
        data=r.read(maximum+1)
        if len(data)>maximum:raise ValueError('Response too large')
    return data
def main():
    dst=ROOT/'public/assets/history';dst.mkdir(parents=True,exist_ok=True)
    records={}
    for topic,id in ITEMS.items():
        url=f'https://collectionapi.metmuseum.org/public/collection/v1/objects/{id}'
        obj=json.loads(read(url,{'collectionapi.metmuseum.org'},2_000_000))
        if obj.get('objectID')!=id or obj.get('isPublicDomain') is not True:raise ValueError(f'No public domain confirmation: {id}')
        image=obj.get('primaryImageSmall') or obj.get('primaryImage')
        data=read(image,{'images.metmuseum.org','collectionapi.metmuseum.org'},15_000_000)
        with Image.open(io.BytesIO(data)) as original:
            if original.width*original.height>40_000_000:raise ValueError('Image too large')
            im=ImageOps.exif_transpose(original).convert('RGB');im.thumbnail((1200,900))
            path=dst/(topic+'.webp');im.save(path,'WEBP',quality=84)
        records[topic]={'object_id':id,'source':obj.get('objectURL'),'image':image,'status':'Met Open Access public domain / CC0','title':obj.get('title'),'date':obj.get('objectDate'),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
        print(topic,im.size,path.stat().st_size,flush=True)
        time.sleep(2)
    (ROOT/'private/image-provenance.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
