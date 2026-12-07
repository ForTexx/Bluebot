"""Merge editorially assigned categories from approved, published multilingual topics."""
import argparse,json,re,sqlite3
from pathlib import Path
LANGS={'cs','sk','en','pl','de','uk'}
BASE={'space','life','civil','culture','science'}
def sync(db,registry,additions):
    categories=json.loads(registry.read_text())
    rows=json.loads(additions.read_text())
    for topic in sorted({r['topic'] for r in rows}):
        group=[r for r in rows if r['topic']==topic]
        if len(group)!=6 or {r['lang'] for r in group}!=LANGS:raise ValueError('Incomplete language group')
        metadata=[r.get('subcategories',{}) for r in group]
        if any(m!=metadata[0] for m in metadata):raise ValueError('Inconsistent category metadata')
        if db.execute("SELECT count(*) FROM articles WHERE topic=? AND status='published'",(topic,)).fetchone()[0]!=6:continue
        for key,labels in metadata[0].items():
            if key in BASE or not re.fullmatch(r'[a-z][a-z-]{1,39}',key):raise ValueError('Invalid category key')
            if set(labels)!=LANGS or not all(isinstance(s,str) and 0<len(s.strip())<=100 for s in labels.values()):raise ValueError('Missing category translations')
            entry=categories.setdefault(key,{'labels':labels,'topics':[]})
            if entry['labels']!=labels:raise ValueError('Conflicting localized category labels')
            if topic not in entry['topics']:entry['topics'].append(topic)
    for entry in categories.values():
        entry['topics']=sorted(set(entry['topics']))
        for topic in entry['topics']:
            if db.execute("SELECT count(*) FROM articles WHERE topic=? AND status='published'",(topic,)).fetchone()[0]!=6:raise ValueError('Category contains unpublished or incomplete topic')
    registry.write_text(json.dumps(categories,ensure_ascii=False,indent=2)+'\n')
    print('CATEGORY_SYNC',len(categories),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,required=True);p.add_argument('--registry',type=Path,required=True);p.add_argument('--additions',type=Path,required=True);a=p.parse_args()
    with sqlite3.connect(a.db) as db:sync(db,a.registry,a.additions)
