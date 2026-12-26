"""Read-only whole-release invariants. Counts can grow when a new event arrives."""

import sqlite3
from unittest import TestCase
from pipeline.contract import RUN


class Snapshot(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)
        cls.addClassCleanup(cls.db.close)
        release = cls.db.execute("SELECT value FROM metadata WHERE key='release_id'").fetchone()[0]
        cls.db.execute(
            "ATTACH DATABASE ? as ax",
            ((RUN / "builds" / release / "apex.sqlite").as_uri() + "?mode=ro",),
        )

    def empty(self, sql):
        self.assertIsNone(self.db.execute(sql + " LIMIT 1").fetchone(), sql)

    # Test the handoff between the scorer and the application, including ties.
    def test_no_scores_on_finishes(self):
        self.empty("SELECT fight_id FROM scores JOIN fights USING(fight_id) WHERE decision=0")

    def test_round_pairs(self):
        self.empty(
            "SELECT fight_id FROM scores GROUP BY fight_id,round_no HAVING count(*)!=2 OR sum(side)!=3"
        )

    def test_round_range(self):
        self.empty(
            "SELECT fight_id FROM scores JOIN fights USING(fight_id) WHERE round_no NOT BETWEEN 1 AND end_round"
        )

    def test_bounds(self):
        self.empty("SELECT fight_id FROM scores WHERE score IS NULL OR score NOT BETWEEN 0 AND 100")

    def test_votes(self):
        self.empty(
            "SELECT fight_id FROM verdicts JOIN fights USING(fight_id) WHERE rounds_a+rounds_b+ties!=end_round"
        )

    def test_tally(self):
        self.empty(
            "SELECT fight_id FROM verdicts WHERE winner_side!=CASE WHEN rounds_a=rounds_b THEN 0 WHEN rounds_a>rounds_b THEN 1 ELSE 2 END"
        )

    def test_credits(self):
        self.empty(
            "SELECT fight_id FROM scores LEFT JOIN round_credits USING(fight_id,side,round_no) GROUP BY fight_id,side,round_no HAVING count(points)=0 OR abs(sum(points)-score)>1e-8"
        )

    def test_no_orphan_vote(self):
        self.empty("SELECT fight_id FROM verdicts EXCEPT SELECT fight_id FROM scores")

    def test_both_corners(self):
        self.empty(
            "SELECT fight_id FROM participants GROUP BY fight_id HAVING sum(side)!=3 OR count(*)!=2"
        )

    def test_control(self):
        self.empty("SELECT fight_id FROM rounds WHERE control_seconds<0 OR control_seconds>seconds")

    def test_judges(self):
        self.empty(
            "SELECT fight_id FROM judge_rounds JOIN fights USING(fight_id) GROUP BY fight_id,judge HAVING count(*)<>end_round"
        )

    def test_all_decisions(self):
        self.empty(
            "SELECT fight_id FROM fights WHERE decision=1 EXCEPT SELECT fight_id FROM verdicts"
        )

    # Test the full experiment matrix rather than a single known configuration.
    def test_masks(self):
        for phase in ("archive", "forward"):
            self.assertEqual(
                {
                    x[0]
                    for x in self.db.execute("SELECT mask FROM ax.summary WHERE phase=?", (phase,))
                },
                set(range(1, 64)),
            )

    def test_baseline_unchanged(self):
        self.empty("SELECT * FROM ax.summary WHERE mask=63 AND (changed!=0 OR base!=hits)")

    def test_reconciled(self):
        self.empty("SELECT * FROM ax.summary WHERE hits-base!=resolved-introduced")

    def test_denominators(self):
        self.empty("SELECT * FROM ax.summary WHERE n<=0 OR hits>n OR sensitive>n OR matched>cards")

    def test_subsets(self):
        self.empty("SELECT * FROM ax.summary WHERE resolved+introduced>changed OR changed>n")

    def test_labels(self):
        self.empty("SELECT * FROM ax.calls WHERE side NOT IN (0,1,2) OR baseline NOT IN (0,1,2)")

    def test_no_early_walk_forward(self):
        self.empty(
            "SELECT fight_id FROM ax.calls JOIN ax.cases_meta USING(fight_id) WHERE phase='forward' AND day<'2018-01-01'"
        )

    def test_calls_match_summary(self):
        self.empty(
            "SELECT phase,mask,count(*) FROM ax.calls GROUP BY phase,mask EXCEPT SELECT phase,mask,n FROM ax.summary"
        )

    def test_nonempty_intervals(self):
        self.empty("SELECT * FROM ax.intervals WHERE low>high")

    def test_thresholds(self):
        self.empty(
            "SELECT * FROM round_leverage WHERE round_change>units OR fight_change>units OR fight_change<round_change"
        )

    def test_no_sparse_responses(self):
        self.empty("SELECT * FROM round_response WHERE n<3 AND mean_change IS NOT NULL")

    def test_response_bounds(self):
        self.empty(
            "SELECT * FROM round_response WHERE mean_change<min_change OR mean_change>max_change"
        )

    # Longitudinal outputs must agree even if a fighter changes divisions.
    def test_provisional(self):
        self.empty("SELECT * FROM ratings WHERE bouts<3 AND (provisional!=1 OR rank IS NOT NULL)")

    def test_no_other_ranks(self):
        self.empty("SELECT * FROM ratings WHERE division='Other' AND rank IS NOT NULL")

    def test_rank_sequence(self):
        self.empty(
            "SELECT division FROM ratings WHERE rank IS NOT NULL GROUP BY division HAVING min(rank)<>1 OR max(rank)<>count(DISTINCT rank) OR count(*)<>max(rank)"
        )

    def test_duration(self):
        self.empty("SELECT * FROM careers WHERE seconds<=0 OR bouts<=0")

    def test_bounded_performance(self):
        self.empty("SELECT * FROM careers WHERE performance NOT BETWEEN 0 AND 100")

    def test_accuracy_scale(self):
        self.empty("SELECT * FROM careers WHERE significant_accuracy NOT BETWEEN 0 AND 1")

    def test_division_totals(self):
        self.empty(
            "SELECT fighter_id,bouts,seconds FROM careers WHERE division='ALL' EXCEPT SELECT fighter_id,sum(bouts),sum(seconds) FROM careers WHERE division!='ALL' GROUP BY fighter_id"
        )

    def test_distributions(self):
        self.empty("SELECT * FROM division_stats WHERE p25>median OR median>p75 OR n<1")

    def test_no_contest(self):
        self.empty(
            "SELECT * FROM history JOIN participants USING(fight_id,fighter_id) WHERE result='NC' AND before!=after AND fight_id NOT IN (SELECT f.fight_id FROM fights f JOIN fights g ON f.date=g.date AND f.fight_id!=g.fight_id JOIN participants a ON a.fight_id=f.fight_id JOIN participants b ON b.fight_id=g.fight_id AND b.fighter_id=a.fighter_id)"
        )

    def test_day_balance(self):
        self.empty(
            "SELECT date FROM (SELECT DISTINCT date,history.division,fighter_id,before,after FROM history JOIN fights USING(fight_id)) GROUP BY date,division HAVING abs(sum(after-before))>1e-6"
        )
