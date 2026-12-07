"""Stable 1000-language-article editorial batches; no automatic publication."""
import argparse, json, sqlite3
from pathlib import Path
SIZE = 1000

def assign(db):
    db.execute('''CREATE TABLE IF NOT EXISTS editorial_batch_items (
      ordinal INTEGER PRIMARY KEY, topic_key TEXT NOT NULL, lang TEXT NOT NULL,
      provisional_year INTEGER, UNIQUE(topic_key,lang))''')
    # Date is only a planning hint. Conflicting or absent dates stay undated.
    with db:
        db.execute('''WITH dates AS (
          SELECT qid,CASE WHEN min(year)=max(year) THEN min(year) END AS y
          FROM rewrite_enriched WHERE year IS NOT NULL GROUP BY qid
        ), base AS (SELECT coalesce(max(ordinal),0) AS n FROM editorial_batch_items),
        missing AS (SELECT t.topic_key,t.lang,d.y,
          row_number() OVER (ORDER BY CASE t.state WHEN 'needs_review' THEN 0 WHEN 'approved' THEN 0 WHEN 'published' THEN 0 WHEN 'needs_facts' THEN 1 WHEN 'needs_translation_or_facts' THEN 1 ELSE 2 END,
          d.y IS NULL,d.y,t.topic_key,CASE t.lang WHEN 'cs' THEN 0 WHEN 'sk' THEN 1 WHEN 'en' THEN 2 WHEN 'pl' THEN 3 WHEN 'de' THEN 4 WHEN 'uk' THEN 5 ELSE 6 END,t.lang) AS rn
          FROM rewrite_tasks t LEFT JOIN dates d ON d.qid=t.topic_key
          LEFT JOIN editorial_batch_items b ON b.topic_key=t.topic_key AND b.lang=t.lang WHERE b.ordinal IS NULL)
        INSERT INTO editorial_batch_items SELECT base.n+missing.rn,missing.topic_key,missing.lang,missing.y FROM missing CROSS JOIN base''')
    assert db.execute('''SELECT count(*) FROM rewrite_tasks t LEFT JOIN editorial_batch_items b USING(topic_key,lang) WHERE b.ordinal IS NULL''').fetchone()[0]==0
    report=[dict(batch=n,items=total,states={}) for n,total in db.execute('SELECT (ordinal-1)/1000+1,count(*) FROM editorial_batch_items GROUP BY 1 ORDER BY 1')]
    for n,state,total in db.execute('''SELECT (b.ordinal-1)/1000+1,coalesce(t.state,'retired_identity'),count(*) FROM editorial_batch_items b LEFT JOIN rewrite_tasks t USING(topic_key,lang) GROUP BY 1,2'''):
        report[n-1]['states'][state]=total
    return report

def export(db,dest):
    report=assign(db);dest.mkdir(parents=True,exist_ok=True)
    for batch in report:
        n=batch['batch'];lo=(n-1)*SIZE+1;hi=n*SIZE
        rows=db.execute('''SELECT b.ordinal,b.topic_key,b.lang,b.provisional_year,coalesce(t.state,'retired_identity') AS state,
          coalesce(e.title,d.title,(SELECT c.title FROM rewrite_pages p JOIN wiki_candidates c USING(edition,pageid) WHERE p.topic_key=b.topic_key AND c.edition=b.lang ORDER BY c.pageid LIMIT 1),(SELECT c.title FROM rewrite_pages p JOIN wiki_candidates c USING(edition,pageid) WHERE p.topic_key=b.topic_key ORDER BY c.edition,c.pageid LIMIT 1)) AS title,
          coalesce(e.body,d.body) AS fact_draft,coalesce(e.evidence,d.facts_json) AS evidence_json,coalesce(e.source_url,d.source_url) AS source_url
          FROM editorial_batch_items b LEFT JOIN rewrite_tasks t USING(topic_key,lang)
          LEFT JOIN rewrite_enriched e ON e.qid=b.topic_key AND e.lang=b.lang
          LEFT JOIN editorial_drafts d ON d.qid=b.topic_key AND d.lang=b.lang
          WHERE b.ordinal BETWEEN ? AND ? ORDER BY b.ordinal''',(lo,hi))
        fields=[c[0] for c in rows.description]
        with (dest/f'batch-{n:03}.jsonl').open('w',encoding='utf-8') as out:
            for row in rows:
                item=dict(zip(fields,row));item['next_step']='write_original_article' if item['state']=='needs_review' and item['fact_draft'] else 'resolve_or_review';item['date_status']='provisional_not_public' if item['provisional_year'] is not None else 'undated'
                out.write(json.dumps(item,ensure_ascii=False)+'\n')
    (dest/'manifest.json').write_text(json.dumps({'batch_size':SIZE,'batches':report,'total':sum(b['items'] for b in report),'note':'Fact drafts are not completed articles. Dates are provisional editorial hints.'},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return report
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    with sqlite3.connect(a.db) as db:
        report=export(db,a.output);assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    print(json.dumps({'batches':len(report),'total':sum(b['items'] for b in report),'first':report[0],'last':report[-1]},ensure_ascii=False))
