#!/usr/bin/env python3
"""Automatically prepare chronological and category metadata in SQLite for editorial review."""
import argparse,json,sqlite3
from pathlib import Path
LANGS=('cs','sk','en','de','pl','uk')
TYPES={'Q5':'people','Q6256':'countries','Q515':'cities','Q82794':'regions','Q8502':'geography','Q4022':'geography','Q165':'geography','Q1656682':'historical-events','Q198':'war-and-peace','Q178561':'war-and-peace','Q11344':'chemistry','Q11173':'chemistry','Q12136':'medicine','Q79529':'medicine','Q7397':'computing','Q9143':'computing','Q11436':'transport','Q571':'literature','Q11424':'film','Q3305213':'art','Q17737':'religion','Q16521':'biology','Q7187':'biology','Q3863':'astronomy','Q634':'astronomy','Q523':'astronomy','Q58734':'geology','Q4830453':'economy','Q43229':'institutions','Q1190554':'historical-events'}
def period(y):
    if y is None:return 'undated'
    for end,key in [(-3000000,'cosmic'),(-3300,'prehistory'),(476,'ancient'),(1500,'medieval'),(1800,'early-modern'),(1914,'industrial'),(1945,'world-wars'),(1991,'postwar'),(2000,'late-20th-century')]:
        if y<end:return key
    return 'contemporary'
def build(cat,source,out):
    with sqlite3.connect(out) as d,sqlite3.connect(cat) as c,sqlite3.connect(source) as s:
        d.executescript("""CREATE TABLE IF NOT EXISTS timeline_queue(topic TEXT PRIMARY KEY,year INTEGER,period TEXT NOT NULL,state TEXT NOT NULL,evidence TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS category_queue(topic TEXT PRIMARY KEY,category TEXT NOT NULL,state TEXT NOT NULL,evidence TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS topic_labels(topic TEXT NOT NULL,lang TEXT NOT NULL,title TEXT NOT NULL,PRIMARY KEY(topic,lang));
        CREATE INDEX IF NOT EXISTS timeline_sort ON timeline_queue(period,year,topic);
        CREATE INDEX IF NOT EXISTS category_sort ON category_queue(category,topic);""")
        with d:
            for (topic,) in c.execute("SELECT DISTINCT topic_key FROM rewrite_tasks WHERE lang IN ('cs','sk','en','de','pl','uk')"):
                d.execute("INSERT OR IGNORE INTO timeline_queue VALUES(?,NULL,'undated','needs_date_evidence','{}')",(topic,))
                d.execute("INSERT OR IGNORE INTO category_queue VALUES(?,'unclassified','needs_category_evidence','{}')",(topic,))
            for topic,lo,hi in c.execute("SELECT qid,min(year),max(year) FROM rewrite_enriched GROUP BY qid"):
                year=lo if lo==hi else None
                d.execute("INSERT INTO timeline_queue VALUES(?,?,?,?,?) ON CONFLICT(topic) DO UPDATE SET year=excluded.year,period=excluded.period,state=excluded.state,evidence=excluded.evidence WHERE timeline_queue.state NOT IN ('approved','published_source')",(topic,year,period(year),'needs_date_review' if year is not None else 'needs_date_evidence',json.dumps({'min_year':lo,'max_year':hi,'source':'rewrite_enriched'})))
            for q,raw in c.execute("SELECT qid,relations FROM rewrite_facts"):
                try:r=json.loads(raw)
                except (ValueError,TypeError):r={}
                matches={TYPES[x] for x in r.get('P31',[])+r.get('P279',[]) if x in TYPES}
                category=next(iter(matches)) if len(matches)==1 else 'unclassified'
                d.execute("INSERT INTO category_queue VALUES(?,?,?,?) ON CONFLICT(topic) DO UPDATE SET category=excluded.category,state=excluded.state,evidence=excluded.evidence WHERE category_queue.state NOT IN ('approved','published_source')",(q,category,'needs_category_review' if len(matches)==1 else 'needs_category_evidence',json.dumps(r,ensure_ascii=False)))
            d.executemany("INSERT OR IGNORE INTO topic_labels VALUES(?,?,?)",c.execute("SELECT qid,lang,title FROM rewrite_enriched WHERE lang IN ('cs','sk','en','de','pl','uk')"))
            for topic,year,category in s.execute("SELECT id,start_year,category FROM topics"):
                d.execute("INSERT INTO timeline_queue VALUES(?,?,?,'published_source','{}') ON CONFLICT(topic) DO UPDATE SET year=excluded.year,period=excluded.period,state=excluded.state",(topic,year,period(year)))
                d.execute("INSERT INTO category_queue VALUES(?,?,'published_source','{}') ON CONFLICT(topic) DO UPDATE SET category=excluded.category,state=excluded.state",(topic,category))
            d.executemany("INSERT INTO topic_labels VALUES(?,?,?) ON CONFLICT(topic,lang) DO UPDATE SET title=excluded.title",s.execute("SELECT topic,lang,title FROM articles WHERE status='published' AND lang IN ('cs','sk','en','de','pl','uk')"))
        assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        return {'timeline':dict(d.execute('SELECT state,count(*) FROM timeline_queue GROUP BY state')),'periods':dict(d.execute('SELECT period,count(*) FROM timeline_queue GROUP BY period')),'categories':dict(d.execute('SELECT category,count(*) FROM category_queue GROUP BY category')),'classification':dict(d.execute('SELECT state,count(*) FROM category_queue GROUP BY state')),'localized_titles':d.execute('SELECT count(*) FROM topic_labels').fetchone()[0]}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--catalogue',required=True,type=Path);p.add_argument('--source',required=True,type=Path);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    r=build(a.catalogue,a.source,a.out/'taxonomy-six.sqlite')
    (a.out/'taxonomy-coverage.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
