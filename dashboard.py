import json, threading, time, webbrowser, sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from contextlib import closing
import ranking_monitor as rankings
import sys
import predictor, modern
from collector import connect, ROOT, METRICS, PAIRS, sync

def query(db,path):
    url=urlsplit(path)
    args=parse_qs(url.query)
    def rows(sql,*params): return list(map(dict,db.execute(sql,params)))
    if url.path=='/api/divisions':
        return predictor.roster(db)
    if url.path=='/api/matchup':
        return predictor.matchup(db,args['division'][0],args['a'][0],args['b'][0],int(args['limit'][0]),args.get('model',['gracie'])[0])
    if url.path=='/api/portrait':
        predictor.attach_history(db)
        row=db.execute('SELECT name FROM performance.profiles WHERE fighter_id=?',(args['id'][0],)).fetchone()
        return predictor.portrait(row[0]) if row else {}
    if url.path=='/api/elo':
        with closing(sqlite3.connect(rankings.STORE.as_uri()+'?mode=ro',uri=True)) as model:
            model.row_factory=sqlite3.Row
            model.execute('BEGIN')
            if 'id' in args:
                return [dict(r) for r in model.execute('SELECT day,before,day_end FROM elo_history WHERE fighter_id=? ORDER BY day',(args['id'][0],))]
            return [dict(r) for r in model.execute('SELECT * FROM leaderboard ORDER BY rating DESC,name,fighter_id')]
    if url.path=='/api/models':
        return [dict(name=name,key=key) for name,key in zip(modern.NAMES,['gracie','couture',*modern.ROUND_MODELS]+[None]*6)]
    if url.path=='/scale':
        key=args.get('model',['gracie'])[0]
        if key not in ('gracie','couture',*modern.ROUND_MODELS):raise ValueError('Unknown model')
        if not db.execute('SELECT 1 FROM main.fights WHERE fight_id=?',(args['id'][0],)).fetchone():
            raise ValueError('Decision not found')
        if key!='gracie':
            return modern.compare(args['id'][0],key)
        if not rankings.STATUS.exists(): return dict(message='Calculating scores…')
        status=json.loads(rankings.STATUS.read_text())
        if status.get('error'):return dict(message='Scorer error: '+status['error'])
        if time.time()-status['heartbeat']>45: return dict(message='Ranking monitor offline')
        with closing(sqlite3.connect(rankings.STORE.as_uri()+'?mode=ro',uri=True)) as score_db:
            score_db.row_factory=sqlite3.Row
            score_db.execute('begin')
            score=score_db.execute('select * from scores where fight_id=?',(args['id'][0],)).fetchone()
            if not score:return dict(message='Waiting for the next scoring update…')
            weights=list(map(dict,score_db.execute('select * from current_weights order by position')))
            changes=[dict(r) for r in score_db.execute('select before,change,day_end from elo_history where fight_id=? order by side',(args['id'][0],))]
            return dict(status=status,score=dict(score),weights=weights,elo=changes)
    if url.path=='/list':
        term='%'+args.get('q',[''])[0].strip()[:100]+'%'
        return rows("""select fight_id,bout,name,date from fights join events using(event_id)
          where bout like ? or name like ? or date like ? order by date desc,fights.rowid limit 100""",term,term,term)
    if url.path=='/info':
        return dict(counts=[db.execute('select count(*) from '+n).fetchone()[0] for n in ('(SELECT DISTINCT event_id FROM fights)','fights','rounds')],
                    last=rows('select * from sync_log order by rowid desc limit 1'),metrics=METRICS)
    if url.path=='/fight':
        fid=args['id'][0]
        return dict(fight=rows('select * from fights join events using(event_id) where fight_id=?',fid)[0],
                    totals=rows('select * from fighter_totals where fight_id=? order by side',fid),
                    rounds=rows('select * from rounds where fight_id=? order by round_no,side',fid))
    raise ValueError()

def edit(db,data):
    key=(data['fight_id'],data['side'],data['round_no'])
    with db:
        db.execute('begin immediate')
        old=dict(db.execute('select * from rounds where fight_id=? and side=? and round_no=?',key).fetchone())
        if old!=data['before']: raise ValueError('Round changed. Reload the page.')
        new=data['values']
        if set(new)!=set(METRICS): raise ValueError('Invalid fields')
        for m,v in new.items():
            if v is not None and (type(v)!=int or not 0<=v<=99999): raise ValueError('Use nonnegative whole numbers or blanks.')
        for pair in PAIRS:
            a,b=new[pair+'_landed'],new[pair+'_attempted']
            if None not in (a,b) and a>b: raise ValueError('Landed cannot exceed attempted.')
        for m,v in new.items():
            if v!=old[m]:
                db.execute("insert into edits values(datetime('now'),?,?,?,?,?,?)",(*key,m,old[m],v))
                db.execute(f'update rounds set {m}=? where fight_id=? and side=? and round_no=?',(v,*key))

class Handler(BaseHTTPRequestHandler):
    def send(self,data,code=200,mime=None):
        raw=isinstance(data,bytes)
        if not raw: data=json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type',(mime or ('text/html' if raw else 'application/json'))+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        route=urlsplit(self.path).path
        if route=='/elo': return self.send((ROOT/'elo.html').read_bytes())
        if route=='/predictor': return self.send((ROOT/'predictor.html').read_bytes())
        if route in ('/predictor.css','/predictor.js'):
            return self.send((ROOT/route[1:]).read_bytes(),mime='text/css' if route.endswith('.css') else 'text/javascript')
        if self.path=='/rankings': return self.send((ROOT/'linear-weights.html').read_bytes())
        if route=='/': return self.send((ROOT/'index.html').read_bytes())
        try:
            with closing(connect()) as db: self.send(query(db,self.path))
        except Exception: self.send({},404)
    def do_POST(self):
        if self.path!='/edit' or self.headers.get('Origin')!=origin or self.headers.get('Content-Type')!='application/json':
            return self.send({},403)
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<16384: raise ValueError('Invalid size')
            with closing(connect()) as db: edit(db,json.loads(self.rfile.read(size)))
            self.send({'saved':True})
        except Exception as e: self.send({'error':str(e)},400)

def monitor():
    while True:
        try:
            sync()
            import evidence
            evidence.refresh()
        except Exception as e: print(e)
        time.sleep(21600)

if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    origin='http://127.0.0.1:'+str(server.server_port)
    print('Open',origin,'| Control-C to stop',flush=True)
    threading.Thread(target=rankings.watch,daemon=True).start()
    if '--use-running-collector' not in sys.argv:
        threading.Thread(target=monitor,daemon=True).start()
    if '--no-browser' not in sys.argv: webbrowser.open(origin)
    try: server.serve_forever()
    except KeyboardInterrupt: server.server_close()
