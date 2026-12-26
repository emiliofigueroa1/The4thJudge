"""Watch committed UFCStats changes and publish the Java scorer's results locally."""
import csv, datetime as dt, fcntl, io, itertools, json, os, re, sqlite3, subprocess, sys, time
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from collector import ROOT, DB, DECISIONS, ALL_DB
import elo, math

STORE = ROOT/'ratings.sqlite'
BIN = ROOT.parent/'.runtime'/'bin'
if not (BIN/'javac').is_file():
    BIN = Path('.')  # Bare java and javac commands use PATH on a fresh clone.
CLASSES = ROOT/'.classes-v2'
JAVA = [str(BIN/'java'),'-cp',str(CLASSES),'Scorer']
STATUS = ROOT/'ratings-status.json'

def atomic(path, text):
    tmp=path.with_name('.'+path.name+'.tmp')
    tmp.write_text(text,encoding='utf8')
    os.replace(tmp,path)

def compile_scorer():
    CLASSES.mkdir(exist_ok=True)
    subprocess.run([str(BIN/'javac'),'-Xlint:all','-d',str(CLASSES),str(ROOT/'Fighter.java'),str(ROOT/'Scorer.java')], check=True)
    return subprocess.check_output(JAVA+['--fields'],text=True).strip().split('\t')

def features(r,history):
    values=dict.fromkeys(["reachCm","heightCm","ageAtFightYears","priorDecisionWins","priorDecisionLosses","priorDecisionWinStreak","priorDecisionWinRate()"])
    # Include only results from earlier dates. Same-day order isn't guaranteed.
    if r['fighter_id']:
        wins,losses,streak=history[r['fighter_id']]
        values.update(priorDecisionWins=wins,priorDecisionLosses=losses,priorDecisionWinStreak=streak)
        values['priorDecisionWinRate()']=wins/(wins+losses) if wins+losses else 0.5
    try:
        day=dt.date.fromisoformat(r['date'])
        dob=dt.datetime.strptime(r['dob'],'%b %d, %Y').date()
        age=day.year-dob.year-((day.month,day.day)<(dob.month,dob.day))
        if age>=15: values['ageAtFightYears']=age
    except (TypeError,ValueError): pass
    ht=re.findall(r'\d+',r['height'] or '')
    reach=re.search(r'\d+(?:\.\d+)?',r['reach'] or '')
    if len(ht)==2: values['heightCm']=(int(ht[0])*12+int(ht[1]))*2.54
    if reach: values['reachCm']=float(reach[0])*2.54
    values['controlTimeSeconds']=r['control_seconds']
    values['takedownsAttempted']=r['takedowns_attempted']
    for key,where in [('significant',''),('total',''),('head','ToHead'),('body','ToBody'),
                      ('leg','ToLegs'),('ground','OnGround'),('distance','AtDistance'),('clinch','InClinch')]:
        prefix='total' if key=='total' else 'significant'
        landed,attempted=r[key+'_landed'],r[key+'_attempted']
        values[prefix+'StrikesLanded'+where]=landed
        values[prefix+'StrikesAttempted'+where]=attempted
        values[prefix+'StrikeAccuracy'+where]=landed/attempted if attempted and landed is not None else None
    return values

def seconds(row):
    minutes,sec = map(int,row['end_time'].split(':'))
    lengths = list(map(int,re.findall(r'\d+',row['time_format'].split('(')[-1])))
    return 60*(minutes+sum(lengths[:row['end_round']-1]))+sec


def history_rows(db):
    # Decision edits override their original archive rows. Include each bout once.
    def select(schema):
        return f"""SELECT t.*,p.fighter_id,pr.dob,pr.height,pr.reach,f.time_format,f.end_time,f.division,
          CASE WHEN p.fighter_id IS NULL THEN EXISTS(
            SELECT 1 FROM fullset.profiles names WHERE names.name=p.fighter
          ) ELSE 0 END AS ambiguous
          FROM {schema}.fighter_totals t JOIN {schema}.participants p USING(fight_id,side)
          JOIN {schema}.fights f USING(fight_id) LEFT JOIN {schema}.profiles pr USING(fighter_id)"""
    sql=select('main')+' UNION ALL '+select('fullset')+"""
      WHERE NOT EXISTS (SELECT 1 FROM main.fights d WHERE d.fight_id=t.fight_id)
      ORDER BY date,fight_id,side"""
    return db.execute(sql).fetchall()


def model_line(key, factors):
    return '\t'.join(['model',key]+[str(f[k]) for f in factors for k in ('points','low','high','preferred')])


def sample_line(key,values,detail):
    return '\t'.join(['detail' if detail else 'total',key]+['' if v is None else str(v) for v in values])


def java_scores(lines):
    result=subprocess.run(JAVA,input='\n'.join(lines)+'\n',capture_output=True,text=True,check=True,timeout=90)
    for line in result.stdout.splitlines():
        score,_,parts=line.partition('\t')
        score=float(score)
        if not 0<=score<=100: raise ValueError('Invalid individual score')
        yield score,json.loads(parts) if parts else None


def score_matchup(weights,fighters):
    ordered=sorted(weights,key=lambda r:r['position'])
    lines=[model_line('now',ordered)]
    for f in fighters:
        lines.append(sample_line('now',[f['values'][w['variable']] for w in ordered],True))
    for f,(score,parts) in zip(fighters,java_scores(lines)):
        f.update(score=round(score,3),earned=parts)


class Calibration:
    def __init__(self,fields):
        self.fields=fields
        self.samples=[[] for _ in fields]
        self.counts=[[0,0,0,0] for _ in fields]
        self.decisions=0

    def observe(self,raw,normalized,times,outcome,decision):
        for i,k in enumerate(self.fields):
            if decision and outcome in (0,1):
                a,b=raw[0][i],raw[1][i]
                c=self.counts[i]
                if a is None or b is None: c[3]+=1
                elif a==b: c[2]+=1
                else:
                    c[1]+=1
                    c[0]+=int((a>b)==bool(outcome))
            for values,t in zip(normalized,times):
                v=values[i]
                # Keep short finishes in ratings but prevent very short rate spikes setting caps.
                if v is not None and (t>=300 or k.startswith('prior') or k in ('reachCm','heightCm','ageAtFightYears')):
                    self.samples[i].append(v)
        if decision and outcome in (0,1):self.decisions+=1

    def scales(self):
        rates=[round(100*w/n,2) if n else 50.0 for w,n,_,_ in self.counts]
        raw=[max(0,round(p*100)-4500) for p in rates]
        total=sum(raw)
        if not total: raise ValueError('No comparable stats')
        cents=[v*10000//total for v in raw]
        order=sorted(range(len(raw)),key=lambda i:raw[i]*10000%total,reverse=True)
        for i in order[:10000-sum(cents)]:cents[i]+=1
        factors=[]
        for i,k in enumerate(self.fields):
            values=sorted(self.samples[i])
            def percentile(q):
                return values[max(0,math.ceil(len(values)*q)-1)] if values else 0
            low=0
            high=percentile(.95)
            if k=='significantStrikesLanded':
                high=max(200,percentile(.99))
            elif k=='totalStrikesLanded':
                high=max(200,percentile(.99))
            elif k in ('heightCm','reachCm','ageAtFightYears'):
                low=percentile(.05)
            elif k=='priorDecisionWinRate()': high=1
            if high<=low: high=max(values or [0])
            if high<=low: low,high=0,max(1,high)
            w,n,t,m=self.counts[i]
            factors.append(dict(position=i,variable=k,win_percent=rates[i],wins=w,comparable=n,ties=t,
                missing=m,points=cents[i]/100,low=low,high=high,preferred='Lower' if rates[i]<50 else 'Higher'))
        return factors


def compute(rows,fields):
    calibration=Calibration(fields)
    history=defaultdict(lambda:[0,0,0])
    bouts=[];lines=[];year=None;model=None
    # Unlinked fighters sharing a name with multiple profiles must not merge their records.
    for day,group in itertools.groupby(rows,lambda r:r['date']):
        if day[:4]!=year:
            year=day[:4]
            if calibration.decisions>=200:
                model=year
                lines.append(model_line(year,calibration.scales()))
        updates=defaultdict(list)
        for fid,pair in itertools.groupby(group,lambda r:r['fight_id']):
            a,b=pair
            if (a['side'],b['side'])!=(1,2):raise ValueError('Incomplete fight '+fid)
            results=(a['result'],b['result'])
            outcome={('W','L'):1,('L','W'):0,('D','D'):.5,('NC','NC'):None}[results]
            decision=a['method'] in DECISIONS
            raw=[];normalized=[];times=[];ids=[]
            for r in (a,b):
                key=r['fighter_id'] or 'unlinked:'+r['fighter']
                if r['ambiguous']:
                    # Avoid merging namesakes across divisions without asserting a profile ID.
                    group=re.sub(r'^(UFC )?(Interim )?| (Title )?Bout$', '', r['division']).strip()
                    key+=':'+group
                ids.append(key)
                vals=features(r,history)
                raw.append([vals[k] for k in fields])
                t=seconds(r)
                times.append(t)
                for k in fields:
                    if ('Landed' in k or 'Attempted' in k or k=='controlTimeSeconds') and vals[k] is not None:
                        vals[k]=vals[k]*900/t if t>0 else None
                normalized.append([vals[k] for k in fields])
                if decision and r['fighter_id']:updates[key].append(r['result'])
            calibration.observe(raw,normalized,times,outcome,decision)
            adjust=bool(model and outcome in (0,1) and min(times)>0 and all(r['rounds_recorded']==r['end_round'] for r in (a,b)))
            if adjust:
                # Compare only observed pairs for the Elo modifier, never reward absent data.
                for side in (0,1):
                    lines.append(sample_line(model,[x if y is not None else None for x,y in zip(normalized[side],normalized[1-side])],False))
            bouts.append(dict(id=fid,date=day,ids=ids,names=[r['fighter']+(' · '+key.split(':')[-1] if r['ambiguous'] else '') for r,key in zip((a,b),ids)],results=results,
                outcome=outcome,decision=decision,values=normalized,adjust=adjust))
        for key,results in updates.items():
            w,l,s=history[key]
            if set(results)=={'W'}:s=None if s is None else s+len(results)
            else:s=None if 'W' in results else 0
            history[key]=[w+results.count('W'),l+results.count('L'),s]
    factors=calibration.scales()
    lines.append(model_line('now',factors))
    for bout in bouts:
        for values in bout['values']:lines.append(sample_line('now',values,bout['decision']))
    output=java_scores(lines)
    for bout in bouts:
        bout['margin']=next(output)[0]-next(output)[0] if bout['adjust'] else 0
    scores=[]
    for bout in bouts:
        (a,x),(b,y)=next(output),next(output)
        scores.append((bout['id'],a,b,json.dumps([x,y]) if x else None,int(bout['decision']),bout['margin']))
    if next(output,None) is not None:raise ValueError('Extra scorer rows')
    board,log=elo.replay(bouts)
    return factors,scores,board,log

def publish(db,fields):
    db.execute('BEGIN')
    try: rows=history_rows(db)
    finally: db.rollback()
    factors,scores,board,log=compute(rows,fields)
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')
    if len(log)!=len(rows) or len(scores)*2!=len(log): raise ValueError('Incomplete replay')
    with closing(sqlite3.connect(STORE,timeout=20)) as store:
        store.executescript("""
        CREATE TABLE IF NOT EXISTS weight_history(
          version TEXT,position INTEGER,variable TEXT,win_percent REAL,wins INTEGER,
          comparable INTEGER,ties INTEGER,missing INTEGER,points REAL,low REAL,high REAL,
          preferred TEXT,PRIMARY KEY(version,position));
        CREATE VIEW IF NOT EXISTS current_weights AS SELECT * FROM weight_history
          WHERE version=(SELECT MAX(version) FROM weight_history) ORDER BY position;
        CREATE TABLE IF NOT EXISTS performance(fight_id TEXT PRIMARY KEY,first REAL,second REAL,
            breakdown TEXT,decision INTEGER,elo_margin REAL);
        CREATE VIEW IF NOT EXISTS scores AS SELECT * FROM performance WHERE decision=1;
        CREATE TABLE IF NOT EXISTS leaderboard(fighter_id TEXT PRIMARY KEY,name TEXT,
            rating REAL,standard REAL,peak REAL,wins INTEGER,losses INTEGER,draws INTEGER,
            nc INTEGER,last_date TEXT,provisional INTEGER);
        CREATE TABLE IF NOT EXISTS elo_history(fight_id TEXT,side INTEGER,fighter_id TEXT,
            day TEXT,result TEXT,before REAL,classic_before REAL,change REAL,classic_change REAL,
            day_end REAL,classic_day_end REAL,PRIMARY KEY(fight_id,side));
        CREATE INDEX IF NOT EXISTS player_history ON elo_history(fighter_id,day);
        """)
        previous=store.execute('select * from current_weights order by position').fetchall()
        records=[tuple(f.values()) for f in factors]
        with store:
            if [row[1:] for row in previous]!=records:
                store.executemany('insert into weight_history values(?,?,?,?,?,?,?,?,?,?,?,?)',[(now,*r) for r in records])
            for table,items in [('performance',scores),('leaderboard',board),('elo_history',log)]:
                store.execute(f'delete from {table}')
                marks=','.join('?' for _ in items[0])
                store.executemany(f'insert into {table} values({marks})',items)
    def export(filename,header,items):
        output=io.StringIO()
        writer=csv.writer(output)
        writer.writerow(header)
        writer.writerows(items)
        atomic(ROOT/filename,output.getvalue())
    export('linear-weights.csv',['Variable','Higher value win %','Wins','Comparable decisions','Ties','Missing','Points','Low','High','Preferred'],
           [r[1:] for r in records])
    export('elo-rankings.csv',['Rank','Fighter','Performance Elo','Standard Elo','Peak performance Elo','Wins','Losses','Draws','NC','Last fight','Provisional','ID'],
        [(i,name,round(score,2),round(base,2),round(peak,2),w,l,d,n,last,flag,key)
         for i,(key,name,score,base,peak,w,l,d,n,last,flag) in enumerate(board,1)])
    total=sum(records[0][4:7])
    html=[]
    for _,key,p,w,n,t,m,points,low,high,direction in sorted(records,key=lambda x:-x[2]):
        html.append(f'<tr><td>{key}</td><td>{p:.2f}%</td><td>{points:.2f}</td><td>{direction}</td><td>{low:.3f}</td><td>{high:.3f}</td><td>{w:,} / {n:,}</td></tr>')
    page=(ROOT/'rankings-template.html').read_text().replace('@ROWS@',''.join(html)).replace('@TOTAL@',f'{total:,}').replace('@TIME@',now)
    atomic(ROOT/'linear-weights.html',page)
    return dict(updated=now,decisions=total,scored=sum(r[4] for r in scores),fights=len(scores),
                fighters=len(board),rated=sum(r[4]!='NC' for r in log)//2,error=None)


def watch(once=False):
    with (ROOT/'.ratings.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX | (fcntl.LOCK_NB if once else 0))
        except BlockingIOError:
            print('Rating agent already running',flush=True)
            return
        while not (DB.exists() and ALL_DB.exists()):
            if once: raise FileNotFoundError('Run collector.py first')
            time.sleep(2)
        with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=15)) as db:
            db.row_factory=sqlite3.Row
            db.execute('ATTACH DATABASE ? AS fullset',(ALL_DB.as_uri()+'?mode=ro',))
            import modern
            previous=fields=modern_version=None
            while True:
                try:
                    version=tuple(db.execute('PRAGMA '+base+'.data_version').fetchone()[0] for base in ('main','fullset'))
                    if version!=previous:
                        if fields is None: fields=compile_scorer()
                        status=publish(db,fields)
                        previous=version
                        print('Scale B.1 / Elo',status,flush=True)
                    stamp=(version,*(p.stat().st_mtime_ns if p.exists() else 0 for p in (modern.CARDS,modern.AUDIT)))
                    if stamp!=modern_version:
                        try:
                            status['modern']=modern.rebuild()
                            modern_version=stamp
                            status.pop('modern_error',None)
                        except Exception as exc:
                            status['modern_error']=str(exc)[:250]
                            if once:raise
                            print('Modern scoring failed',exc,flush=True)
                    atomic(STATUS,json.dumps(dict(status,heartbeat=time.time())))
                    if once:return
                except Exception as exc:
                    msg=str(exc)+(getattr(exc,'stderr',None) or '')[:300]
                    atomic(STATUS,json.dumps(dict(error=msg,heartbeat=time.time())))
                    if once: raise
                    previous=None
                    print(msg,flush=True)
                time.sleep(10)


if __name__=='__main__':watch('--once' in sys.argv)
