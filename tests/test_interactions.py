from contextlib import closing
import sqlite3
import unittest
from pipeline.contract import RUN
from pipeline.interaction_audit import report


class Interactions(unittest.TestCase):
    def test_score_sensitivity(self):
        with closing(
            sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            self.assertFalse(
                db.execute("""
              SELECT 1 FROM round_leverage l
              JOIN round_credits c USING(fight_id,round_no,side,factor)
              WHERE last_point>c.points+1e-8 OR last_point<0 OR
              (units=1 AND abs(last_point-c.points)>1e-8) LIMIT 1""").fetchone()
            )
            self.assertEqual(
                db.execute("select count(*) from round_leverage").fetchone(),
                db.execute("select count(*) from round_credits where points>0").fetchone(),
            )
            self.assertIn("Matched MAE", report(db))

    def test_reconstruct_prior_matches(self):
        # Independent SQL check over both decisions and finishes. Same day and rematch excluded.
        with closing(
            sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            db.execute(
                "attach database ? as evidence",
                ((RUN / "stats/rounds.sqlite").resolve().as_uri() + "?mode=ro",),
            )
            db.executescript("""
              CREATE TEMP TABLE periods AS
              SELECT f.fight_id,f.date,f.division,r.side,r.round_no,a.fighter_id fighter,b.fighter_id rival,
                r.significant_landed start,next.significant_landed finish,opp.*
              FROM fights f JOIN evidence.rounds r USING(fight_id)
              JOIN evidence.rounds opp ON opp.fight_id=f.fight_id AND opp.round_no=r.round_no AND opp.side=3-r.side
              JOIN participants a ON a.fight_id=f.fight_id AND a.side=r.side
              JOIN participants b ON b.fight_id=f.fight_id AND b.side=3-r.side
              LEFT JOIN evidence.rounds next ON next.fight_id=f.fight_id AND next.round_no=r.round_no+1
                AND next.side=r.side AND next.seconds=300
              WHERE r.seconds=300 AND f.division!='Other';
              CREATE INDEX temp.history_key ON periods(fighter,division,round_no,date);
            """)
            self.assertFalse(
                db.execute("""
                SELECT 1 FROM round_context c JOIN periods p USING(fight_id,round_no,side)
                LEFT JOIN periods h ON h.fighter=p.fighter AND h.rival!=p.rival AND p.date>h.date
                  AND p.round_no=h.round_no AND p.division=h.division AND h.start IS NOT NULL AND h.significant_landed IS NOT NULL
                GROUP BY c.fight_id,c.round_no,c.side HAVING count(h.start)<>c.n OR
                abs(avg(h.start)-c.produced)>1e-8 OR abs(avg(h.significant_landed)-c.faced)>1e-8
                OR abs(c.produced+c.volume+c.conversion-p.start)>1e-8 LIMIT 1""").fetchone()
            )
            for field in [
                "knockdowns",
                "control_seconds",
                "leg_landed",
                "body_landed",
                "head_landed",
                "reversals",
                "takedowns_landed",
            ]:
                self.assertFalse(
                    db.execute(
                        f"""
                    SELECT 1 FROM round_response e JOIN periods p USING(fight_id,round_no,side)
                    LEFT JOIN periods h ON h.fighter=p.fighter AND h.rival!=p.rival AND p.date>h.date
                      AND p.round_no=h.round_no AND p.division=h.division AND abs(p.start-h.start)<=5
                      AND h.{field}<e.threshold AND h.finish IS NOT NULL
                    WHERE e.exposure=?
                    GROUP BY e.fight_id,e.round_no,e.side HAVING count(h.start)<>e.n OR
                    e.observed<>p.{field} OR e.starting<>p.start OR e.following<>p.finish OR
                    (e.n<3)<>(e.mean_change IS NULL) OR abs(avg(h.finish-h.start)-e.mean_change)>1e-8
                    OR min(h.finish-h.start)<>e.min_change OR max(h.finish-h.start)<>e.max_change LIMIT 1
                """,
                        (field,),
                    ).fetchone(),
                    field,
                )

    def test_every_threshold_by_exhaustive_removal(self):
        import csv
        from pipeline.s3 import current

        with (current() / "private/curves.tsv").open() as fp:
            refs = {
                r["factor"]: float(r["reference_90_per_5min"])
                for r in csv.DictReader(fp, delimiter="\t")
            }

        def sign(x):
            return 0 if abs(x) < 1e-9 else 1 if x > 0 else -1

        with closing(
            sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            for (
                factor,
                units,
                last,
                round_change,
                fight_change,
                points,
                seconds,
                margin,
                lead,
            ) in db.execute("""
                SELECT l.factor,l.units,l.last_point,l.round_change,l.fight_change,c.points,r.seconds,
                 s.score-o.score,(v.rounds_a-v.rounds_b)*(3-2*l.side)
                FROM round_leverage l JOIN scores s USING(fight_id,round_no,side)
                JOIN round_credits c USING(fight_id,round_no,side,factor)
                JOIN rounds r USING(fight_id,round_no,side)
                JOIN verdicts v USING(fight_id)
                JOIN scores o ON o.fight_id=l.fight_id AND o.side=3-l.side AND o.round_no=l.round_no"""):
                rate = 300 / (seconds * refs[factor])
                maximum = points / (1 - 10 ** (-units * rate))
                first = decisive = None
                original = sign(margin)
                for k in range(1, units + 1):
                    drop = points - maximum * (1 - 10 ** (-(units - k) * rate))
                    if k == 1:
                        self.assertAlmostEqual(last, drop, places=8)
                    vote = sign(margin - drop)
                    if first is None and vote != original:
                        first = k
                    if sign(lead - original + vote) != sign(lead):
                        decisive = k
                        break
                self.assertEqual((round_change, fight_change), (first, decisive))


class SparseAudit(unittest.TestCase):
    # Do not report zero-percent sensitivity when no observations exist yet.
    def test_empty(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""CREATE TABLE verdicts(fight_id);
            CREATE TABLE round_leverage(fight_id,factor,fight_change);
            CREATE TABLE fights(fight_id,date);
            CREATE TABLE round_response(fight_id,round_no,side,exposure,starting,following,mean_change,n);""")
            self.assertIn("no observations", report(db))
