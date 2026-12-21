"""Read-only matchup data for the predictor. All methods supply performance data. Only decisions supply outcomes."""
import datetime as dt
import re
import modern
import sqlite3
import subprocess
import unicodedata
from collections import defaultdict
from contextlib import closing
from functools import lru_cache
from urllib.parse import urlsplit

from ranking_monitor import STORE, features, score_matchup, seconds
from collector import ALL_DB, METRICS, DECISIONS

DIVISIONS = {
    'Flyweight': 125, 'Bantamweight': 135, 'Featherweight': 145,
    'Lightweight': 155, 'Welterweight': 170, 'Middleweight': 185,
    'Light Heavyweight': 205, 'Heavyweight': 265,
    "Women's Strawweight": 115, "Women's Flyweight": 125,
    "Women's Bantamweight": 135, "Women's Featherweight": 145,
}
division_pattern = re.compile(r"\b(" + "|".join(map(re.escape, sorted(DIVISIONS,key=len,reverse=True))) + r")\b",re.I)
canonical = {d.lower(): d for d in DIVISIONS}


def division(label):
    match = division_pattern.search(label)
    return canonical[match.group().lower()] if match else None


def attach_history(db):
    # The default connection remains the decisions DB. Qualify all performance tables.
    if not any(row[1]=='performance' for row in db.execute('PRAGMA database_list')):
        db.execute('ATTACH DATABASE ? AS performance',(ALL_DB.as_uri()+'?mode=ro',))


def roster(db):
    attach_history(db)
    groups = {d:{} for d in DIVISIONS}
    for r in db.execute("""SELECT f.division,p.fighter_id,p.fighter,pr.nickname,e.date,
        count(*) OVER (PARTITION BY p.fighter_id) AS career_count,
        max(e.date) OVER (PARTITION BY p.fighter_id) AS career_last
        FROM performance.participants p JOIN performance.fights f USING(fight_id)
        JOIN performance.events e USING(event_id) JOIN performance.profiles pr USING(fighter_id)
        ORDER BY e.date DESC"""):
        group = division(r['division'] or '')
        if group:
            groups[group].setdefault(r['fighter_id'], dict(id=r['fighter_id'],name=r['fighter'],
                nickname=r['nickname'] or '',last=r['career_last'],count=r['career_count']))
    return [dict(name=k,limit=DIVISIONS[k],fighters=list(v.values())) for k,v in groups.items() if len(v)>1]


def summarize(rows,limit,expanded=False):
    # Counts are converted to a common 15-minute duration. Accuracy uses pooled counts.
    all_results = [r['result'] for r in rows if r['method'] in DECISIONS]
    wins,losses = all_results.count('W'),all_results.count('L')
    streak = next((i for i,v in enumerate(all_results) if v!='W'),len(all_results))
    sample = rows[:limit] if limit else rows
    # Only measured fight time enters the denominator, including partial last rounds.
    timed = [(r,seconds(r)) for r in sample if r['rounds_recorded']==r['end_round']]
    timed = [(r,t) for r,t in timed if t>0]
    aggregate = dict(sample[0])
    aggregate['date'] = dt.date.today().isoformat()
    for field in METRICS:
        valid = [(r,t) for r,t in timed if r[field] is not None]
        duration = sum(t for _,t in valid)
        aggregate[field] = sum(r[field] for r,_ in valid)*900/duration if duration else None
    vals = features(aggregate, {aggregate['fighter_id']:(wins,losses,streak)})
    if expanded:
        # Sum the same attempts in both numerator and denominator for each rate.
        pooled={}
        for prefix,fields in [('',('takedowns_landed','takedowns_attempted')),('opp_',modern.ATTACK)]:
            valid=[r for r,_ in timed if all(r[prefix+k] is not None for k in fields)]
            for k in fields:
                pooled[prefix+k]=sum(r[prefix+k] for r in valid) if valid else None
        opponent={k:pooled['opp_'+k] for k in modern.ATTACK}
        vals.update(modern.extra(aggregate,opponent))
        vals['takedownAccuracy']=modern.extra({**aggregate,**pooled},opponent)['takedownAccuracy']
    if not all_results:
        # A fighter with only finishes has no evidence for decision-record comparisons.
        for key in ('priorDecisionWinRate()','priorDecisionWins','priorDecisionLosses','priorDecisionWinStreak'):
            vals[key]=None
    # Remove floating point noise between mathematically equal ratios.
    vals = {k:round(v,10) if v is not None else None for k,v in vals.items()}
    return dict(values=vals,record=[wins,losses,all_results.count('D')],form=all_results[:5],
                used=len(sample),measured=len(timed),seconds=sum(t for _,t in timed))


def matchup(db,group,left,right,limit,version="gracie"):
    if version not in ("gracie","couture"):raise ValueError("Invalid career model")
    if group not in DIVISIONS or left==right or limit not in (0,3,5):
        raise ValueError('Invalid matchup')
    history = {left:[],right:[]}
    attach_history(db)
    # Prefer editable decision rows over their source copies. Never count one fight twice.
    sums=','.join(f'CASE WHEN count(r.{m})=f.end_round THEN sum(r.{m}) END AS {m}' for m in METRICS)
    sums+=','+','.join(f'CASE WHEN count(o.{m})=f.end_round THEN sum(o.{m}) END AS opp_{m}' for m in modern.ATTACK)
    def source(schema,condition):
        return f"""SELECT p.fighter_id,p.result,e.date,f.fight_id,f.division,f.end_time,f.time_format,
          f.end_round,pr.dob,pr.reach,pr.height,f.method,count(r.round_no) AS rounds_recorded,{sums}
          FROM {schema}.participants p JOIN {schema}.profiles pr USING(fighter_id)
          JOIN {schema}.fights f USING(fight_id) JOIN {schema}.events e USING(event_id)
          LEFT JOIN {schema}.rounds r USING(fight_id,side)
          LEFT JOIN {schema}.rounds o ON o.fight_id=p.fight_id AND o.side=3-p.side AND o.round_no=r.round_no
          WHERE p.fighter_id IN (?,?) AND {condition} GROUP BY p.fight_id,p.side"""
    sql=source('main','f.method IN (?,?,?)')+' UNION ALL '+source(
        'performance','NOT EXISTS (SELECT 1 FROM main.fights d WHERE d.fight_id=f.fight_id)')
    sql+=' ORDER BY 3 DESC,4'
    # Division determines eligibility only. Apply any recent-bout limit after pooling.
    for row in db.execute(sql,(left,right,*DECISIONS,left,right)):
        history[row['fighter_id']].append(row)
    if not all(any(division(r['division'] or '')==group for r in rows) for rows in history.values()):
        raise ValueError('Both fighters need a fight in this division')
    opposing = {r['fight_id'] for r in history[right]}
    meetings = [dict(date=r['date'],result=r['result'],method=r['method']) for r in history[left]
                if r['method'] in DECISIONS and r['fight_id'] in opposing]
    with closing(sqlite3.connect(STORE.as_uri()+'?mode=ro',uri=True)) as model:
        model.row_factory=sqlite3.Row
        model.execute('BEGIN')
        weights=[dict(r) for r in model.execute('SELECT * FROM current_weights ORDER BY position')]
        ratings={r['fighter_id']:dict(r) for r in model.execute('SELECT * FROM leaderboard WHERE fighter_id IN (?,?)',(left,right))}
    if len(weights)!=28: raise ValueError('Waiting for scoring weights')
    if version=='couture':
        with closing(modern.ro(modern.STORE)) as db:
            weights=modern.get_model(db,'couture')['weights']
    fighters=[summarize(history[k],limit,version=='couture') for k in (left,right)]
    score_matchup(weights,fighters)
    for key,fighter in zip((left,right),fighters):
        fighter['elo']=ratings.get(key)
    return dict(fighters=fighters,weights=weights,meetings=meetings)


def slug(name):
    name=unicodedata.normalize('NFKD',name).encode('ascii','ignore').decode().lower()
    return re.sub('[^a-z0-9]+','-',name.replace("'","")).strip('-')


@lru_cache(maxsize=256)
def portrait(name):
    """Use only the official public profile's matching image URL. No image storage."""
    from bs4 import BeautifulSoup
    profile='https://www.ufc.com/athlete/'+slug(name)
    try:
        html=subprocess.check_output(['curl','-fsL','--proto','=https','--max-time','6',profile])
        img=BeautifulSoup(html,'html.parser').select_one('img.hero-profile__image')
        if img and slug(img.get('alt',''))==slug(name):
            src=img.get('src','')
            if urlsplit(src).scheme=='https' and urlsplit(src).hostname in ('ufc.com','www.ufc.com'):
                return dict(src=src,profile=profile)
    except (OSError,subprocess.SubprocessError):
        pass
    return {}
