"""Temporary offline translation of original English article inputs. No API keys.
Output is a private review checkpoint; nothing is added to the runtime.
"""
import argparse,hashlib,json,re,os,time
from pathlib import Path
LANGS=('cs','sk','pl','de','uk')
def digest(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--limit',type=int,default=5);a=p.parse_args()
    if not 1<=a.limit<=1000:raise ValueError('Batch size must be 1..1000')
    import argostranslate.package as pkg
    import argostranslate.translate as tr
    from importlib.metadata import version
    sources=[json.loads(f.read_text(encoding='utf-8')) for f in sorted(a.input.glob('*.en.json'))]
    assert sources and all(s['lang']=='en' and re.fullmatch(r'[a-z0-9-]+',s['topic']) and len(s['body'].split())>=200 and s['sources'] for s in sources)
    a.output.mkdir(parents=True,exist_ok=True)
    jobs=[]
    for s in sources:
        for lang in LANGS:
            out=a.output/f"{s['topic']}.{lang}.json"
            if out.exists():
                existing=json.loads(out.read_text())
                if existing.get('source_sha256')==digest(s['title']+'\n'+s['body']) and existing.get('lang')==lang:continue
            jobs.append((s,lang,out))
    jobs=jobs[:a.limit]
    if not jobs:print('NO_PENDING_TRANSLATIONS');return
    targets={lang for _,lang,_ in jobs}
    installed={(x.from_code,x.to_code) for x in pkg.get_installed_packages()}
    if any(('en',lang) not in installed for lang in targets):
        pkg.update_package_index();available=pkg.get_available_packages()
        for lang in sorted(targets):
            if ('en',lang) in installed:continue
            choices=[m for m in available if m.from_code=='en' and m.to_code==lang]
            if not choices:raise RuntimeError('No direct language model for '+lang)
            model=choices[-1];pkg.install_from_path(model.download())
            print('MODEL_INSTALLED',lang,flush=True)
    translations={x.code:x for x in tr.get_installed_languages()}
    count=0
    for s,lang,out in jobs:
        translator=translations['en'].get_translation(translations[lang])
        if translator is None:raise RuntimeError('Direct translator unavailable '+lang)
        blocks=s['body'].split('\n\n')
        converted=[]
        for block in blocks:
            is_heading=block.startswith('## ')
            value=block[3:] if is_heading else block
            result=translator.translate(value).strip()
            if not result or (result==value and len(value.split())>10):raise RuntimeError('Empty or unchanged translation')
            converted.append(('## ' if is_heading else '')+result.replace('\n',' '))
        body='\n\n'.join(converted)
        if body.count('\n## ')!=s['body'].count('\n## ') or len(body.split())<len(s['body'].split())*0.5:raise RuntimeError('Incomplete translation')
        record={**s,'lang':lang,'title':translator.translate(s['title']).strip(),'body':body,'source_sha256':digest(s['title']+'\n'+s['body']),'engine':'Argos Translate '+version('argostranslate'),'review_state':'needs_language_and_fact_review'}
        tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(out)
        count+=1;print('TRANSLATED',s['topic'],lang,len(body.split()),flush=True)
    print('TRANSLATION_CHECKPOINT',count,flush=True)
if __name__=='__main__':main()
