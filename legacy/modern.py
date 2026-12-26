"""Modern whole-bout and independent round comparisons. Never alter legacy Elo."""
from collections import defaultdict
from contextlib import closing
from itertools import groupby
import datetime as dt
import json
import math
import sqlite3
import subprocess

from collector import ALL_DB, DB, ROOT, DECISIONS
import ranking_monitor as rm

START = '2011-01-01'
CARDS = ROOT.parent/'scorecards.sqlite'
AUDIT = ROOT.parent/'round_stats.sqlite'
STORE = ROOT/'modern.sqlite'
NAMES = ['Royce Gracie','Randy Couture','Matt Hughes','GSP','Anderson Silva','DJ',
         'Khabib Nurmagomedov','Islam Makhachev','Alexander Volkanovski','Jon Jones']
ROUND_MODELS = ('hughes','gsp')
EXTRA = ['knockdowns','takedownsLanded','submissionAttempts','reversals',
         'takedownAccuracy','opponentAttackFailureRate']
ATTACK = ['significant_landed','significant_attempted','takedowns_landed','takedowns_attempted']


def defense(opp):
    sl,sa,tl,ta = (opp[k] for k in ATTACK)
    if None in (sl,sa,tl,ta) or not sa+ta or sl>sa or tl>ta:
        return None
    return (sa+ta-sl-tl)/(sa+ta)


def extra(r, opponent):
    td,attempt = r['takedowns_landed'],r['takedowns_attempted']
    return dict(zip(EXTRA,[r['knockdowns'],td,r['submission_attempts'],r['reversals'],
        td/attempt if attempt and td is not None else None, defense(opponent)]))


def pace(k,v,t):
    if k in EXTRA[:4] or 'Landed' in k or 'Attempted' in k or k=='controlTimeSeconds':
        return v*900/t if v is not None and t>0 else None
    return v


def ro(path):
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=20)
    db.row_factory=sqlite3.Row
    return db


def read_cards():
    cards=defaultdict(list)
    if CARDS.exists():
        with closing(ro(CARDS)) as db:
            for row in db.execute('SELECT fight_id,judge,round_no,first,second,source FROM judge_rounds ORDER BY judge'):
                cards[row['fight_id'],row['round_no']].append(dict(row))
    return cards


def majority(votes):
    if len(votes)!=3 or len({r['judge'] for r in votes})!=3:
        return None
    if sum(r['first']>r['second'] for r in votes)>=2:return 1
    if sum(r['first']<r['second'] for r in votes)>=2:return 0
    return None


class Model:
    def __init__(self,key,fields,cutoff=None):
        self.cutoff=cutoff
        self.key=key
        self.fields=fields
        self.samples=[]
        self.cal=rm.Calibration(fields)

    def observe(self,pair,seconds,outcome,history,number=0,votes=None):
        raw,normalized=[],[]
        for i,r in enumerate(pair):
            vals=rm.features(r,history)
            vals.update(extra(r,pair[1-i]))
            raw.append([vals[k] for k in self.fields])
            normalized.append([pace(k,vals[k],seconds) for k in self.fields])
        decision=pair[0]['method'] in DECISIONS
        if not self.cutoff or pair[0]['date']<self.cutoff:
            self.cal.observe(raw,normalized,[seconds]*2,outcome,decision)
        if decision:
            self.samples.append((pair[0]['fight_id'],number,normalized,votes or []))

    def scales(self):
        return self.cal.scales()

    def publish(self,store):
        if not self.cal.decisions:return
        weights=self.scales()
        lines=[rm.model_line(self.key,weights)]
        for _,_,pair,_ in self.samples:
            for values in pair:lines.append(rm.sample_line(self.key,values,True))
        results=rm.java_scores(lines)
        store.execute('INSERT INTO models VALUES (?,?,?,?)',(self.key,json.dumps(weights),self.cal.decisions,
                      dt.datetime.now(dt.timezone.utc).isoformat()))
        for fid,n,_,votes in self.samples:
            a,b=next(results),next(results)
            store.execute('INSERT INTO comparisons VALUES (?,?,?,?,?,?,?)',
                (self.key,fid,n,a[0],b[0],json.dumps([a[1],b[1]]),json.dumps(votes)))
        if next(results,None) is not None:raise ValueError('Unexpected Java result count')


def transfer_weights(weights, fields):
    """Retain the exact relative point values and endpoints of the in-fight factors."""
    by_name={w['variable']:w for w in weights}
    selected=[by_name[k] for k in fields]
    total=math.fsum(w['points'] for w in selected)
    if total<=0 or len(fields)!=len(set(fields)):
        raise ValueError('Invalid round factor selection')
    return [dict(w,position=i,points=w['points']*100/total) for i,w in enumerate(selected)]


class GSP(Model):
    """Score Hughes's round observations with Couture's fight calibration."""
    def __init__(self,whole,rounds):
        self.key='gsp'
        self.fields=rounds.fields
        self.samples=rounds.samples
        self.cal=whole.cal
        self.cutoff=whole.cutoff

    def scales(self):
        return transfer_weights(self.cal.scales(),self.fields)


def fit(cutoff=None):
    fight_fields,round_fields=[line.split('\t') for line in subprocess.check_output(
        rm.JAVA+['--expanded'],text=True).splitlines()]
    whole=Model('couture',fight_fields,cutoff)
    rounds=Model('hughes',round_fields,cutoff)
    cards=read_cards()
    excluded=set()
    if AUDIT.exists():
        with closing(ro(AUDIT)) as audit:
            excluded={r[0] for r in audit.execute("SELECT DISTINCT fight_id FROM round_audit WHERE status!='matched'")}
    with closing(ro(DB)) as db:
        db.execute('ATTACH DATABASE ? AS fullset',(ALL_DB.as_uri()+'?mode=ro',))
        db.execute('BEGIN')
        fights=rm.history_rows(db)
        # Use the editable pair for decisions. Keep all methods for pace thresholds.
        rows=db.execute("""SELECT r.*,e.date,f.method,f.end_round,f.end_time,f.time_format
            FROM main.rounds r JOIN main.fights f USING(fight_id) JOIN main.events e USING(event_id)
            WHERE e.date>=? UNION ALL
            SELECT r.*,e.date,f.method,f.end_round,f.end_time,f.time_format
            FROM fullset.rounds r JOIN fullset.fights f USING(fight_id) JOIN fullset.events e USING(event_id)
            WHERE e.date>=? AND NOT EXISTS(SELECT 1 FROM main.fights WHERE fight_id=r.fight_id)
            ORDER BY 1,3,2""",(START,START)).fetchall()
    history=defaultdict(lambda:[0,0,0])
    for day,group in groupby(fights,lambda r:r['date']):
        updates=defaultdict(list)
        for fid,bout in groupby(group,lambda r:r['fight_id']):
            a,b=bout
            if day>=START and fid not in excluded and all(r['rounds_recorded']==r['end_round'] for r in (a,b)):
                label={'W':1,'L':0}.get(a['result'])
                whole.observe([a,b],rm.seconds(a),label,history)
            # Retain genuine prior career history even for a 2011 debut in the sample.
            if a['method'] in DECISIONS:
                for r in (a,b):
                    if r['fighter_id']:updates[r['fighter_id']].append(r['result'])
        for key,results in updates.items():
            w,l,s=history[key]
            streak=s+len(results) if s is not None and set(results)=={'W'} else (None if 'W' in results else 0)
            history[key]=[w+results.count('W'),l+results.count('L'),streak]
    for key,group in groupby(rows,lambda r:(r['fight_id'],r['round_no'])):
        if key[0] in excluded:continue
        pair=[dict(r, fighter_id=None,dob=None,height=None,reach=None) for r in group]
        if [r['side'] for r in pair]!=[1,2]:continue
        first=pair[0]
        n=key[1]
        seconds=300 if n<first['end_round'] else rm.seconds(first)-300*(n-1)
        if not 0<seconds<=300:continue
        votes=cards.get(key,[])
        rounds.observe(pair,seconds,majority(votes),history,n,votes)
    return whole,rounds,GSP(whole,rounds)


def rebuild():
    models=fit()
    with closing(sqlite3.connect(STORE,timeout=30)) as db, db:
        db.executescript("""
          CREATE TABLE IF NOT EXISTS models(model TEXT PRIMARY KEY,weights TEXT,labels INTEGER,updated TEXT);
          CREATE TABLE IF NOT EXISTS comparisons(model TEXT,fight_id TEXT,round_no INTEGER,
          first REAL,second REAL,breakdown TEXT,votes TEXT, PRIMARY KEY(model,fight_id,round_no));""")
        db.execute('DELETE FROM models')
        db.execute('DELETE FROM comparisons')
        for model in models:model.publish(db)
    return {m.key:m.cal.decisions for m in models}


def get_model(db,key):
    row=db.execute('SELECT * FROM models WHERE model=?',(key,)).fetchone()
    if row is None:return None
    return dict(weights=json.loads(row['weights']),status=dict(decisions=row['labels'],updated=row['updated']))


def compare(fid,key):
    if not STORE.exists():return dict(message='Preparing modern models…')
    with closing(ro(STORE)) as db:
        db.execute('BEGIN')
        model=get_model(db,key)
        if not model:return dict(message='Waiting for complete judge scorecards.')
        rows=[dict(r) for r in db.execute('SELECT * FROM comparisons WHERE model=? AND fight_id=? ORDER BY round_no',(key,fid))]
    if not rows:return dict(message='Outside the modern sample or missing verified statistics. Choose Royce Gracie for the full archive.')
    return dict(**model,score=rows[0],rounds=rows if key in ROUND_MODELS else [],elo=[])


if __name__=='__main__':
    rm.compile_scorer()
    print(rebuild())
