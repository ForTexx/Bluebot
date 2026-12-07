"""Offline translation workbench: approved original text in, review-only text out."""
import argparse,hashlib,json,re,sqlite3,urllib.request
from pathlib import Path
LANGS={'sk':'Slovak','en':'English','pl':'Polish','de':'German','uk':'Ukrainian'}
MODEL='qwen2.5:7b'
def translate(body,lang):
    req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=json.dumps({
        'model':MODEL,'stream':False,'system':'You are a professional translator. Translate the supplied original Czech article into '+LANGS[lang]+'. Preserve every fact, all paragraphs and ## headings. Use clear natural language for non-experts. Never add, omit or explain facts. Return only the translation.',
        'prompt':body,'options':{'temperature':0.1,'num_ctx':4096,'num_predict':1800,'num_thread':2}
    }).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=240) as r:data=json.loads(r.read(500000))
    if not data.get('done') or data.get('done_reason')!='stop':raise ValueError('Incomplete model output')
    return data['response'].strip()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--limit',type=int,choices=[1,2],default=1);p.add_argument('--topic',default='universe');a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(a.db) as db:
        source=db.execute("SELECT title,body FROM articles WHERE topic=? AND lang='cs' AND status='published'",(a.topic,)).fetchone()
        if not source:raise ValueError('Approved Czech source missing')
        title,body=source
        digest=hashlib.sha256(body.encode()).hexdigest()
        pending=[]
        for lang in LANGS:
            path=a.output/(a.topic+'-'+lang+'.json')
            if path.exists() and json.loads(path.read_text()).get('source_sha256')==digest:continue
            pending.append((lang,path))
        for lang,path in pending[:a.limit]:
            result=translate(body,lang)
            if result==body or len(result.split())<len(body.split())*.55 or len(result.split())>len(body.split())*2 or len(re.findall(r'(?m)^## ',result))!=len(re.findall(r'(?m)^## ',body)) or re.search(r'https?://|<[^>]+>',result):raise ValueError('Translation failed basic structure/length checks')
            # Only technical checks passed. Independent linguistic review remains mandatory.
            record={'topic':a.topic,'lang':lang,'source_lang':'cs','source_title':title,'source_sha256':digest,'model':MODEL,'body':result,'state':'needs_linguistic_review','word_count':len(result.split())}
            tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n');tmp.replace(path)
            print('TRANSLATION_SAVED',a.topic,lang,record['word_count'],flush=True)
        print('TRANSLATION_CHECKPOINT',len(list(a.output.glob('*.json'))),'remaining',max(0,len(pending)-a.limit),flush=True)
if __name__=='__main__':main()
