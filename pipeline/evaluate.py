"""Read-only chronological assessment. No fitting, rankings or model edits."""

import sqlite3, json
from contextlib import closing
from .contract import RUN


def evaluate():
    with closing(
        sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        report = {}
        for group, scope in [("all", "1=1"), ("split", "method='Decision - Split'")]:
            n, hits, ties = db.execute(
                """SELECT count(*),sum(v.winner_side=p.side),sum(v.winner_side=0)
            FROM fights f JOIN participants p USING(fight_id) JOIN verdicts v USING(fight_id)
            WHERE date>='2024-01-01' AND p.result='W' AND """
                + scope
            ).fetchone()
            report[group] = dict(scored=n, agree=hits, tied=ties)
        n, hits = db.execute("""WITH panel AS (SELECT fight_id,round_no,
            CASE WHEN sum(first>second)>=2 THEN 1 WHEN sum(second>first)>=2 THEN 2 END winner
            FROM judge_rounds GROUP BY 1,2 HAVING count(DISTINCT judge)=3)
            SELECT count(*),sum(CASE WHEN a.score-b.score>=1e-9 THEN 1 WHEN b.score-a.score>=1e-9 THEN 2 ELSE 0 END=p.winner)
            FROM panel p JOIN fights f USING(fight_id) JOIN scores a USING(fight_id,round_no)
            JOIN scores b USING(fight_id,round_no) WHERE a.side=1 AND b.side=2 AND p.winner IS NOT NULL AND f.date>='2024-01-01'""").fetchone()
        report["rounds"] = dict(scored=n, agree=hits)
        return report


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
