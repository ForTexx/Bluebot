#!/usr/bin/env python3
"""Merge only assigned topic rows from disjoint workers; retain original evidence."""
import argparse,sqlite3,json,pathlib
from local_author_six import open_db
def merge(base, shards):
    n=len(shards)
    with open_db(base) as d:
        for i,p in enumerate(shards):
            d.execute('ATTACH DATABASE ? AS worker',(str(p),))
            assert d.execute('PRAGMA worker.integrity_check').fetchone()[0]=='ok'
            # Ensure every shard used the same factual checkpoint.
            assert not d.execute("SELECT topic_key,lang,source_hash FROM worker.fact_inputs EXCEPT SELECT topic_key,lang,source_hash FROM main.fact_inputs").fetchone()
            assert not d.execute("SELECT topic_key,lang,source_hash FROM main.fact_inputs EXCEPT SELECT topic_key,lang,source_hash FROM worker.fact_inputs").fetchone()
            with d:
                for table,key in [('local_author_queue','topic_key'),('article_sections','topic'),('research_inputs','topic'),('longform_articles','topic_key')]:
                    where=f'CAST(substr({key},2) AS INTEGER) % ? = ?'
                    d.execute(f'DELETE FROM main.{table} WHERE {where}',(n,i))
                    d.execute(f'INSERT INTO main.{table} SELECT * FROM worker.{table} WHERE {where}',(n,i))
            d.execute('DETACH DATABASE worker')
        assert d.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        return {'language_tasks':d.execute('SELECT count(*) FROM local_author_queue').fetchone()[0],
                'states':dict(d.execute('SELECT state,count(*) FROM local_author_queue GROUP BY state')),
                'longform_drafts':d.execute('SELECT count(*) FROM longform_articles').fetchone()[0],
                'languages':['cs','sk','en','de','pl','uk'],
                'fact_texts':d.execute('SELECT count(*) FROM fact_inputs WHERE length(trim(body))>0').fetchone()[0],
                'saved_sections':d.execute('SELECT count(*) FROM article_sections WHERE word_count>0').fetchone()[0],
                'partial_articles':d.execute('SELECT count(*) FROM (SELECT DISTINCT topic,lang FROM article_sections WHERE word_count>0)').fetchone()[0],
                'saved_words':d.execute('SELECT coalesce(sum(word_count),0) FROM article_sections').fetchone()[0],
                'research_topics':d.execute('SELECT count(DISTINCT topic) FROM research_inputs').fetchone()[0],
                'workers':n}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--base',required=True,type=pathlib.Path)
    p.add_argument('--shards',nargs='+',required=True,type=pathlib.Path)
    p.add_argument('--report',required=True,type=pathlib.Path)
    a=p.parse_args()
    report=merge(a.base,a.shards)
    a.report.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)
