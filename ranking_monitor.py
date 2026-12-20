"""Watch committed UFCStats changes and publish the Java scorer's results locally."""
import csv, datetime as dt, fcntl, io, itertools, json, os, re, sqlite3, subprocess, sys, time
from collections import defaultdict
from contextlib import closing
from pathlib import Path
from collector import ROOT, DB, DECISIONS

STORE = ROOT/'scoring.sqlite'
BIN = ROOT/'.runtime'/'bin'
if not (BIN/'javac').is_file():
    BIN = Path('.')  # Bare java and javac commands use PATH on a fresh clone.
CLASSES = ROOT/'.classes'
JAVA = [str(BIN/'java'),'-cp',str(CLASSES),'Scorer']
STATUS = ROOT/'scorer-status.json'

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

def batch(db,fields):
    rows=db.execute("""SELECT t.*,p.fighter_id,pr.height,pr.reach,pr.dob FROM fighter_totals t
        JOIN participants p USING(fight_id,side) LEFT JOIN profiles pr USING(fighter_id)
        WHERE t.method IN (?,?,?) ORDER BY t.date,t.fight_id,t.side""",DECISIONS).fetchall()
    history=defaultdict(lambda:[0,0,0])
    for date,day in itertools.groupby(rows,lambda r:r['date']):
        updates=defaultdict(list)
        for fid,pair in itertools.groupby(day,lambda r:r['fight_id']):
            a,b=pair
            result={('W','L'):1,('L','W'):2,('D','D'):0}[a['result'],b['result']]
            line=[fid,str(result)]
            for r in (a,b):
                vals=features(r,history)
                line.extend('' if vals[k] is None else str(vals[k]) for k in fields)
                if r['fighter_id']: updates[r['fighter_id']].append(r['result'])
            yield '\t'.join(line)
        for key,results in updates.items():
            w,l,s=history[key]
            if set(results)=={'W'}: s=None if s is None else s+len(results)
            else: s=None if 'W' in results else 0
            history[key]=[w+results.count('W'),l+results.count('L'),s]

def publish(db,fields):
    data='\n'.join(batch(db,fields))+'\n'
    lines=subprocess.run(JAVA,input=data,text=True,capture_output=True,check=True,timeout=90).stdout.splitlines()
    weights=[];scores=[]
    for line in lines:
        tag,key,*values=line.split('\t')
        if tag=='W': weights.append((key,*map(int,values)))
        elif tag=='S':
            a,b,mask=values
            if len(mask)!=28 or float(a)+float(b)!=100: raise ValueError('Invalid score')
            scores.append((key,float(a),float(b),mask))
    if len(weights)!=28 or sum(w[-1] for w in weights)!=10000 or len(scores)!=data.count('\n'):
        raise ValueError('Incomplete scale')
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='microseconds')
    total=sum(weights[0][3:6])
    with closing(sqlite3.connect(STORE,timeout=20)) as store:
        store.executescript("""
        CREATE TABLE IF NOT EXISTS weight_history(
          version TEXT,position INTEGER,variable TEXT,win_percent REAL,wins INTEGER,
          comparable INTEGER,ties INTEGER,missing INTEGER,points REAL,PRIMARY KEY(version,position));
        CREATE VIEW IF NOT EXISTS current_weights AS SELECT * FROM weight_history
          WHERE version=(SELECT MAX(version) FROM weight_history) ORDER BY position;
        CREATE TABLE IF NOT EXISTS scores(fight_id TEXT PRIMARY KEY,first REAL,second REAL,allocation TEXT);
        """)
        previous=store.execute('select * from current_weights order by position').fetchall()
        records=[(i,k,p/100,w,n,t,m,points/100) for i,(k,p,w,n,t,m,points) in enumerate(weights)]
        with store:
            if [row[1:] for row in previous]!=records:
                store.executemany('insert into weight_history values(?,?,?,?,?,?,?,?,?)',[(now,*r) for r in records])
            store.execute('delete from scores')
            store.executemany('insert into scores values(?,?,?,?)',scores)
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(['Variable','Higher value win %','Wins','Comparable decisions','Ties','Missing','Scale B points','Preferred value'])
    html=[]
    for _,key,p,w,n,t,m,points in sorted(records,key=lambda x:-x[2]):
        direction='Lower' if p<50 else 'Higher'
        writer.writerow([key,f'{p:.2f}',w,n,t,m,f'{points:.2f}',direction])
        html.append(f'<tr><td>{key}</td><td>{p:.2f}%</td><td>{points:.2f}</td><td>{direction}</td><td>{w:,} / {n:,}</td><td>{t:,}</td><td>{m:,}</td></tr>')
    page=(ROOT/'rankings-template.html').read_text().replace('@ROWS@',''.join(html)).replace('@TOTAL@',f'{total:,}').replace('@TIME@',now)
    atomic(ROOT/'decision-rankings.csv',output.getvalue())
    atomic(ROOT/'decision-rankings.html',page)
    return dict(updated=now,decisions=total,scored=len(scores),error=None)

def watch(once=False):
    with (ROOT/'.ranking.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX | (fcntl.LOCK_NB if once else 0))
        except BlockingIOError:
            print('Ranking monitor already running',flush=True)
            return
        with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=15)) as db:
            db.row_factory=sqlite3.Row
            previous=fields=None
            while True:
                try:
                    version=db.execute('PRAGMA data_version').fetchone()[0]
                    if version!=previous:
                        if fields is None: fields=compile_scorer()
                        status=publish(db,fields)
                        previous=version
                        print('Scale B',status,flush=True)
                    atomic(STATUS,json.dumps(dict(status,heartbeat=time.time())))
                    if once:return
                except Exception as exc:
                    msg=str(exc)+(getattr(exc,'stderr',None) or '')[:300]
                    atomic(STATUS,json.dumps(dict(error=msg,heartbeat=time.time())))
                    if once:raise
                    print(msg,flush=True)
                time.sleep(10)

if __name__=='__main__':watch('--once' in sys.argv)
