"""Compare later completed fights to weights learned strictly before the cutoff."""
from collections import Counter,defaultdict
from contextlib import closing
import modern
import ranking_monitor as rm


def replay(cutoff='2024-01-01'):
    with closing(modern.ro(modern.DB)) as db:
        later={fid:(label,method,n) for fid,label,method,n in db.execute("""
            SELECT fight_id,result,method,end_round FROM fights JOIN events USING(event_id)
            JOIN participants USING(fight_id) WHERE side=1 AND date>=?""",(cutoff,))}
    for model in modern.fit(cutoff):
        if not model.cal.decisions:continue
        weights=model.scales()
        lines=[rm.model_line(model.key,weights)]
        samples=[s for s in model.samples if s[0] in later]
        for _,_,pair,_ in samples:
            for v in pair:lines.append(rm.sample_line(model.key,v,False))
        scores=rm.java_scores(lines)
        decisions=defaultdict(list)
        counts=Counter()
        for fid,n,_,votes in samples:
            a=next(scores)[0]
            b=next(scores)[0]
            decisions[fid].append(a-b)
            judge=modern.majority(votes)
            if n and judge is not None:
                counts['rounds']+=1
                counts['match_round']+=int(a!=b and (a>b)==bool(judge))
        for fid,edges in decisions.items():
            result,method,n=later[fid]
            if result not in ('W','L') or len(edges)!=(n if model.key in modern.ROUND_MODELS else 1):continue
            rounds=sum((edge>0)-(edge<0) for edge in edges)
            direction=1 if result=='W' else -1
            match=int(rounds*direction>0)
            if model.key in modern.ROUND_MODELS:
                counts['match_average']+=int(sum(edges)*direction>0)
                counts['opposite_winners']+=int(rounds*sum(edges)<0)
            counts['fights']+=1
            counts['match_fight']+=match
            if method=='Decision - Split':
                counts['split']+=1
                counts['match_split']+=match
        print(model.key,cutoff,dict(counts))


if __name__=='__main__':
    rm.compile_scorer()
    replay()
