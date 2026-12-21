"""Independent release of modern fighter rounds and individual judge cards."""
from contextlib import closing
import fcntl
import gzip
import os
import time
import traceback

from collector import ROOT, ALL_DB, DB
import ingestion as ing
import modern
import round_agent
import scorecard_agent


def snapshot(audit, cards, archive):
    files = {}
    tables = {}
    def add(table, rows):
        raw = b''.join(ing.encode(dict(row)) for row in rows)
        if not raw:
            raise ValueError('No evidence for '+table)
        data = gzip.compress(raw, compresslevel=6, mtime=0)
        sha = ing.digest(data)
        key = f'v1/{table}/{sha}.jsonl.gz'
        files[ing.ROUND,key] = data
        tables[table] = dict(key=key, rows=raw.count(b'\n'), sha256=sha)
    with closing(modern.ro(audit)) as db:
        db.execute('ATTACH DATABASE ? AS cards',(cards.as_uri()+'?mode=ro',))
        db.execute('ATTACH DATABASE ? AS archive',(archive.as_uri()+'?mode=ro',))
        db.execute('BEGIN')
        add('rounds',db.execute("""SELECT r.*,p.fighter_id,e.date,f.division,f.method
            FROM verified_rounds r JOIN archive.fights f USING(fight_id)
            JOIN archive.events e USING(event_id) JOIN archive.participants p USING(fight_id,side)
            WHERE date>=? ORDER BY fight_id,round_no,side""",(modern.START,)))
        add('judge_rounds',db.execute("""SELECT j.*,c.build,p.fighter_id AS first_id,q.fighter_id AS second_id,e.date
            FROM cards.judge_rounds j CROSS JOIN cards.release c
            JOIN archive.fights f USING(fight_id) JOIN archive.events e USING(event_id)
            JOIN archive.participants p ON p.fight_id=f.fight_id AND p.side=1
            JOIN archive.participants q ON q.fight_id=f.fight_id AND q.side=2
            WHERE date>=? ORDER BY j.fight_id,j.round_no,j.judge""",(modern.START,)))
    return files,ing.encode(dict(schema_version=1,since=modern.START,datasets={ing.ROUND:tables}))


def export():
    files,manifest=snapshot(modern.AUDIT,modern.CARDS,ALL_DB)
    local=ing.publish(ing.Local(ing.OUT,ing.ROUND),files,manifest)
    print('Round evidence local writes',local,flush=True)
    if os.environ.get('JUDGE_S3_ENABLED')=='1' and os.environ.get('JUDGE_ROUND_BUCKET'):
        import boto3
        target=ing.S3(boto3.client('s3'),os.environ['JUDGE_ALL_BUCKET'],os.environ['JUDGE_DECISION_BUCKET'],
                      evidence=os.environ['JUDGE_ROUND_BUCKET'])
        print('Round evidence S3 writes',ing.publish(target,files,manifest),flush=True)


def refresh():
    """Called after collector sync. Recheck after a week or on a new fight."""
    ing.OUT.mkdir(exist_ok=True)
    with (ing.OUT/'.evidence.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with closing(modern.ro(ALL_DB)) as db:
            count=str(db.execute('SELECT count(*) FROM fights').fetchone()[0])
        for path,task in [(modern.AUDIT,round_agent.refresh),(modern.CARDS,scorecard_agent.sync)]:
            marker=ing.OUT/('.'+path.stem+'-count')
            if path.exists() and time.time()-path.stat().st_mtime<7*86400 and marker.exists() and marker.read_text()==count:
                continue
            try:
                task()
                marker.write_text(count)
            except Exception:
                traceback.print_exc()
        if modern.AUDIT.exists() and modern.CARDS.exists():
            export()


if __name__=='__main__':
    refresh()
