"""Local UFCStats archive and incremental collector. Python 3.9+."""
import csv, io, sqlite3, subprocess, time, sys, re
from collections import defaultdict
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
DB = ROOT.parent/'ufc.sqlite'  # Decision archive and scoring targets
ALL_DB = ROOT.parent/'all_fights.sqlite'  # Performance history for every method
MIRROR = 'https://raw.githubusercontent.com/Greco1899/scrape_ufc_stats/main/ufc_'
BASE = 'https://ufcstats.com/'
DECISIONS = ('Decision - Unanimous', 'Decision - Split', 'Decision - Majority')
PAIRS = ['significant','total','takedowns','head','body','leg','distance','clinch','ground']
METRICS = ['knockdowns','submission_attempts','reversals','control_seconds'] + [
    name+'_'+suffix for name in PAIRS for suffix in ['landed','attempted']]
def connect(path=None):
    db=sqlite3.connect(path or DB,timeout=30)
    db.execute('pragma foreign_keys=on')
    db.row_factory=sqlite3.Row
    return db

def schema(db, *, decisions_only=True):
    cols=','.join(f'{m} INTEGER CHECK({m}>=0)' for m in METRICS)
    sums=','.join(f'CASE WHEN COUNT({m})=f.end_round THEN SUM({m}) END AS {m}' for m in METRICS)
    db.executescript(f"""
    CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY,name TEXT UNIQUE,date TEXT,location TEXT,url TEXT);
    CREATE TABLE IF NOT EXISTS profiles(fighter_id TEXT PRIMARY KEY,name TEXT,nickname TEXT,height TEXT,weight TEXT,reach TEXT,stance TEXT,dob TEXT,url TEXT);
    CREATE TABLE IF NOT EXISTS fights(fight_id TEXT PRIMARY KEY,event_id TEXT REFERENCES events,bout TEXT,division TEXT,method TEXT,end_round INTEGER,end_time TEXT,time_format TEXT,referee TEXT,details TEXT,url TEXT,source TEXT);
    CREATE INDEX IF NOT EXISTS event_fights ON fights(event_id);
    CREATE TABLE IF NOT EXISTS participants(fight_id TEXT REFERENCES fights,side INTEGER CHECK(side IN (1,2)),fighter TEXT,result TEXT,fighter_id TEXT REFERENCES profiles,PRIMARY KEY(fight_id,side));
    CREATE TABLE IF NOT EXISTS rounds(fight_id TEXT,side INTEGER,round_no INTEGER CHECK(round_no>0),{cols},PRIMARY KEY(fight_id,side,round_no), FOREIGN KEY(fight_id,side) REFERENCES participants);
    CREATE TABLE IF NOT EXISTS sync_log(checked_utc TEXT, status TEXT);
    CREATE TABLE IF NOT EXISTS edits(edited_utc TEXT,fight_id TEXT,side INTEGER,round_no INTEGER,metric TEXT,previous INTEGER,current INTEGER);
    CREATE VIEW IF NOT EXISTS fighter_totals AS
    SELECT e.date,e.name AS event,f.bout,p.fighter,p.result,f.method,p.fight_id,p.side,
    COUNT(r.round_no) AS rounds_recorded,f.end_round,{sums}
    FROM participants p JOIN fights f USING(fight_id) JOIN events e USING(event_id)
    LEFT JOIN rounds r USING(fight_id,side) GROUP BY p.fight_id,p.side;
    CREATE VIEW IF NOT EXISTS round_comparison AS
    SELECT e.date,e.name AS event,f.bout,p.fighter,p.result,r.*
    FROM rounds r JOIN participants p USING(fight_id,side) JOIN fights f USING(fight_id) JOIN events e USING(event_id);
    """)
    if decisions_only:
        db.executescript(f"""
    CREATE TRIGGER IF NOT EXISTS decisions_insert BEFORE INSERT ON fights
    WHEN NEW.method IS NULL OR NEW.method NOT IN {DECISIONS}
    BEGIN SELECT RAISE(ABORT,'Only judge decisions allowed'); END;
    CREATE TRIGGER IF NOT EXISTS decisions_update BEFORE UPDATE OF method ON fights
    WHEN NEW.method IS NULL OR NEW.method NOT IN {DECISIONS}
    BEGIN SELECT RAISE(ABORT,'Only judge decisions allowed'); END;
        """)
    db.execute('CREATE INDEX IF NOT EXISTS fighter_history ON participants(fighter_id, fight_id)')


def project_decisions(db, history_file):
    """Atomically copy new decision bouts. Existing corrections take priority."""
    db.execute('ATTACH DATABASE ? AS history',(str(history_file),))
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.execute("""CREATE TEMP TABLE incoming AS
                SELECT fight_id FROM history.fights WHERE method IN (?,?,?)
                AND NOT EXISTS (SELECT 1 FROM main.fights d WHERE d.fight_id=history.fights.fight_id)""", DECISIONS)
            count=db.execute('SELECT count(*) FROM incoming').fetchone()[0]
            if count:
                for table in ('events','profiles'):
                    db.execute(f'INSERT OR IGNORE INTO main.{table} SELECT * FROM history.{table}')
                for table in ('fights','participants','rounds'):
                    db.execute(f'INSERT INTO main.{table} SELECT * FROM history.{table} WHERE fight_id IN (SELECT fight_id FROM incoming)')
                if db.execute("""SELECT 1 FROM incoming i LEFT JOIN main.participants p USING(fight_id)
                    GROUP BY i.fight_id HAVING count(p.side)<>2 LIMIT 1""").fetchone():
                    raise ValueError('Incomplete decision import')
            db.execute('DROP TABLE incoming')
        return count
    finally:
        db.execute('DETACH DATABASE history')


def fetch(url):
    return subprocess.check_output(['curl','-fsSL','--max-time','90','--retry','1',url]).decode('utf-8-sig')

def uid(url):
    return url.strip('/').split('/')[-1]
def clean(s):
    return ' '.join(s.split())
def count(s):
    return None if s in ('---','--','-','') else int(float(s))
def values(row):
    ctrl=row[12]
    seconds=None if ':' not in ctrl else sum(int(v)*n for v,n in zip(ctrl.split(':'),(60,1)))
    out=[count(row[i]) for i in (4,10,11)]+[seconds]
    for i in (5,7,8,13,14,15,16,17,18):
        parts=row[i].split(' of ')
        if len(parts)==1 and count(parts[0]) is None: parts=['','']
        if len(parts)!=2: raise ValueError(row)
        out.extend(map(count,parts))
    return out

def add(db,table,data):
    db.execute(f"INSERT INTO {table} VALUES ({','.join('?' for _ in data)})",data)

def save(db,event_id,result,stats,source,profile_ids=None):
    event,bout,outcome,division,method,end,clock,fmt,ref,details,url=result
    if not method: raise ValueError("Missing method")
    fid=uid(url)
    names=bout.split(' vs. ')
    if len(names)!=2 or len(outcome.split('/'))!=2: raise ValueError(bout)
    add(db,'fights',[fid,event_id,bout,division,method,int(end),clock,fmt,ref,details,url,source])
    for side,(name,res) in enumerate(zip(names,outcome.split('/')),1):
        add(db,'participants',[fid,side,name,res,(profile_ids or {}).get(name)])
    actual=[(r[2],r[3]) for r in stats if r[2]]
    expected=[('Round '+str(n),name) for n in range(1,int(end)+1) for name in names]
    if actual and sorted(actual)!=sorted(expected):
        raise ValueError('Incomplete fighter pairs for '+bout)
    for r in stats:
        if not r[2]: continue
        rn=int(r[2].split()[-1])
        if rn>int(end): raise ValueError((bout,rn,end))
        add(db,'rounds',[fid,names.index(r[3])+1,rn]+values(r))

def archive(db,local=False):
    def rows(key):
        path=ROOT/'cache'/(key+'.csv')
        data=path.read_text() if local else fetch(MIRROR+key+'.csv')
        stream=csv.reader(io.StringIO(data))
        next(stream)
        return [[clean(x) for x in r] for r in stream if r]
    results=rows('fight_results')
    known={r[0] for r in db.execute('select fight_id from fights')}
    # The mirror supplies bulk CSVs. Stage every new bout once, including finishes.
    pending={(r[0],r[1]) for r in results if uid(r[-1]) not in known}
    if not pending: return 0
    # Keep same-card rematches in source order until their round slices are split.
    results=[r for r in results if tuple(r[:2]) in pending]
    events=rows('event_details')
    profiles=rows('fighter_tott')
    nick={uid(r[-1]):r[2] for r in rows('fighter_details')}
    grouped=defaultdict(list)
    for r in rows('fight_stats'):
        if tuple(r[:2]) in pending: grouped[tuple(r[:2])].append(r)
    with db:
        for name,url,date,place in events:
            db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)',(uid(url),name,datetime.strptime(date,'%B %d, %Y').date().isoformat(),place,url))
        db.execute("INSERT OR IGNORE INTO events VALUES('road46','UFC - Road to UFC 4.6','2025-08-22','Shanghai, China','https://www.ufc.com/event/road-ufc-season-4-semifinals')")
        ids={r[1]:r[0] for r in db.execute('select * from events')}
        names=defaultdict(list)
        for name,h,w,reach,stance,dob,url in profiles:
            key=uid(url)
            db.execute('INSERT OR IGNORE INTO profiles VALUES(?,?,?,?,?,?,?,?,?)',(key,name,nick.get(key),h,w,reach,stance,dob,url))
            names[name].append(key)
        unique={n:k[0] for n,k in names.items() if len(k)==1}
        number=0
        unknown={uid(r[-1]) for r in results if r[0] not in ids}-known-{uid(r[-1]) for r in results if r[0] in ids}
        if unknown: raise ValueError('Archive event list pending for '+str(len(unknown))+' fights')
        # Same-event rematches occur in early tournaments. Split in source order.
        for result in results:
            event,bout=result[:2]
            fid=uid(result[-1])
            stats=grouped[event,bout]
            take=2*int(result[5])
            grouped[event,bout]=stats[take:]
            if fid in known or event not in ids: continue
            if not stats: raise ValueError('Archive not synchronized yet: '+bout)
            save(db,ids[event],result,stats[:take],'Greco1899',unique)
            known.add(fid)
            number+=1
    return number

def page(path):
    from bs4 import BeautifulSoup
    time.sleep(2)
    html=fetch(BASE+path)
    if 'Checking your browser' in html:
        raise RuntimeError('UFCStats requires browser verification')
    return BeautifulSoup(html,'html.parser')

def label(node):
    return clean(node.get_text(' ',strip=True)) if node else ''

def link_id(href):
    key=uid(href)
    if not re.fullmatch('[a-f0-9]{16}',key): raise ValueError('Unexpected source ID')
    return key

def parse_fight(doc,event_id,event,fid,db):
    method=label(doc.select_one('.b-fight-details__text-item_first')).partition(':')[2].strip()
    if not method: return False
    people=doc.select('.b-fight-details__person')
    names=[label(p.select_one('a')) for p in people]
    results=[label(p.select_one('.b-fight-details__person-status')).upper() for p in people]
    if len(names)!=2 or any(v not in ('W','L','D','NC') for v in results):
        raise ValueError('Incomplete result '+fid)
    profile_ids={}
    for name,p in zip(names,people):
        key=link_id(p.select_one('a')['href'])
        profile_ids[name]=key
        db.execute('INSERT OR IGNORE INTO profiles(fighter_id,name,url) VALUES(?,?,?)',(key,name,BASE+'fighter-details/'+key))
    bout=' vs. '.join(names)
    fields={}
    for item in doc.select('.b-fight-details__text-item, .b-fight-details__text-item_first, .b-fight-details__text'):
        k,_,v=label(item).partition(':')
        if item.name!='p' or k.lower()=='details': fields[k.strip().lower()]=v.strip()
    result=[event,bout,'/'.join(results),label(doc.select_one('.b-fight-details__fight-title')),
            fields['method'],fields['round'],fields['time'],fields.get('time format',''),
            fields.get('referee',''),fields.get('details',''),BASE+'fight-details/'+fid]
    tables=doc.select('table.b-fight-details__table')
    def pairs(table):
        return [[[label(p) for p in td.select('p')] for td in tr.select('td')]
                for tr in table.select('tbody tr') if tr.select('td')]
    totals,targets=pairs(tables[1]),pairs(tables[3])
    if len(totals)!=int(fields['round']) or len(targets)!=len(totals): raise ValueError('Incomplete rounds')
    stats=[]
    for n,(a,b) in enumerate(zip(totals,targets),1):
        if a[0]!=names or b[0]!=names: raise ValueError('Unexpected fighter order')
        for side in range(2):
            stats.append([event,bout,'Round '+str(n)]+[x[side] for x in a+b[3:]])
    save(db,event_id,result,stats,'UFCStats',profile_ids)
    return True

def direct(db):
    doc=page('statistics/events/completed?page=all')
    links=doc.select('a[href*="/event-details/"]')
    if not links: raise ValueError('No completed event list')
    known={r[0] for r in db.execute('select distinct event_id from fights')}
    added=0
    # Check the newest card again for late results, plus newly listed events.
    for i,link in enumerate(links):
        key=link_id(link['href'])
        if i and key in known: continue
        name=label(link)
        event=page('event-details/'+key)
        rows=event.select('tr[data-link*="/fight-details/"]')
        if not rows: continue
        meta=[label(el).partition(':')[2].strip() for el in event.select('.b-list__box-list-item')]
        date=datetime.strptime(meta[0],'%B %d, %Y').date().isoformat()
        with db:
            db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)',(key,name,date,meta[1],BASE+'event-details/'+key))
            for row in rows:
                fid=link_id(row['data-link'])
                if db.execute('select 1 from fights where fight_id=?',(fid,)).fetchone(): continue
                if parse_fight(page('fight-details/'+fid),key,name,fid,db): added+=1
    return added

def sync():
    from contextlib import closing
    with closing(connect()) as decisions, closing(connect(ALL_DB)) as history:
        schema(decisions)
        schema(history,decisions_only=False)
        messages=[]
        # Bulk bootstrap first so a fresh installation need not crawl the entire site.
        for title,task in [('Archive',archive),('UFCStats',direct)]:
            try:
                if task is direct and not history.execute('select 1 from fights limit 1').fetchone():
                    messages.append('Waiting for initial archive')
                    continue
                messages.append(f'{title} added {task(history)} fights')
            except Exception as error:
                messages.append(f'{title}: {str(error)[:180]}')
        added=project_decisions(decisions, ALL_DB)
        messages.append(f'{added} new decisions')
        try:
            from ingestion import run
            messages.append(run())
        except Exception as error:
            # Keep collection available offline. The next sync retries publication.
            messages.append(f'Ingestion failed ({type(error).__name__}). Run ingestion.py for details.')
        now=datetime.now(timezone.utc).isoformat(timespec='seconds')
        status=' · '.join(messages)
        for db in (history,decisions):
            with db: add(db,'sync_log',[now,status])
        print(now,status,flush=True)


if __name__=='__main__':
    sync()
    while '--watch' in sys.argv:
        time.sleep(6*3600)
        sync()
