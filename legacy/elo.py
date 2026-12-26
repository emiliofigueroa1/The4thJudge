"""Chronological standard Elo and a bounded performance adjustment. No outcome multipliers."""
from collections import defaultdict, Counter
from itertools import groupby

START, K = 1500.0, 32.0


def update(left, right, result, margin=0):
    # Limit performance's influence on K. A lower-scoring winner still gains rating.
    expected = 1 / (1 + 10 ** ((right-left) / 400))
    modifier = 0 if result == .5 else max(-.25, min(.25, (2*result-1)*margin/100))
    return K*(1+modifier)*(result-expected)


def replay(bouts):
    ratings = defaultdict(lambda: [START,START])
    peaks = {}
    records = defaultdict(Counter)
    names, last, log = {}, {}, []
    for day, group in groupby(bouts, lambda b:b['date']):
        changes = defaultdict(lambda: [0.,0.])
        entries=[]
        for bout in group:
            ids=bout['ids']
            a,b=ids
            if a==b: raise ValueError('Conflicting fighter identities')
            outcome=bout['outcome']
            for key,name in zip(ids,bout['names']):
                names[key]=name
                last[key]=day
            delta=standard=0.
            if outcome is not None:
                delta=update(ratings[a][0],ratings[b][0],outcome,bout['margin'])
                standard=update(ratings[a][1],ratings[b][1],outcome)
            for i,key in enumerate(ids):
                sign=1-2*i
                result=bout['results'][i]
                records[key][result]+=1
                changes[key][0]+=sign*delta
                changes[key][1]+=sign*standard
                entries.append((bout['id'],i+1,key,day,result,*ratings[key],sign*delta,sign*standard))
        # All same-day bouts use start-of-day ratings. No guessed tournament order.
        for key,(delta,standard) in changes.items():
            ratings[key][0]+=delta
            ratings[key][1]+=standard
            peaks[key]=max(peaks.get(key,START),ratings[key][0])
        log.extend((*entry,*ratings[entry[2]]) for entry in entries)
    board=[]
    for key,(rating,standard) in ratings.items():
        r=records[key]
        board.append((key,names[key],rating,standard,peaks[key],r['W'],r['L'],r['D'],r['NC'],last[key],int(key.startswith('unlinked:'))))
    return sorted(board,key=lambda r:(-r[2],r[1],r[0])),log
