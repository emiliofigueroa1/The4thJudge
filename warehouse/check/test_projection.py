"""Run the dbt project's dialect-neutral joins against isolated, in-memory fixtures."""

import re
import sqlite3
import sys
import unittest
from pathlib import Path

WAREHOUSE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WAREHOUSE.parent))
from pipeline.contract import JAVA, TABLES


def model_sql(name):
    path = WAREHOUSE / (name + ".sql")
    sql = path.read_text(encoding="utf-8")
    return re.sub(r"\{\{\s*ref\('([a-z_]+)'\)\s*\}\}", r"\1", sql)


def projections(db):
    for model in (
        "eligible_fights",
        "fct_java_input",
        "marts/mart_fighter_history",
        "marts/mart_decisions",
        "marts/mart_rounds",
        "marts/mart_judge_rounds",
    ):
        db.execute(f"create temp view {model.split('/')[-1]} as " + model_sql("models/" + model))


class WarehouseTests(unittest.TestCase):
    def setUp(self):
        db = self.db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for name, ddl in TABLES.items():
            db.execute(f"create table stg_{name}({ddl})")
        for fight in (
            "scored",
            "finish",
            "legacy",
            "unlinked",
            "namesake",
            "missing",
            "unsafe",
            "unequal",
            "unverified",
            "zero",
            "modern_legacy",
        ):
            date = "2009-12-12" if fight == "legacy" else "2022-10-22"
            result = "Decision - Split" if fight == "scored" else "KO/TKO"
            db.execute(
                "insert into stg_fights values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    fight,
                    "e",
                    "Event",
                    date,
                    "Lightweight",
                    result,
                    2,
                    "5:00",
                    "Ref",
                    int(fight == "scored"),
                ),
            )
            for side in (1, 2):
                fighter = "a" if side == 1 or fight == "namesake" else "b"
                if side == 2 and fight == "unlinked":
                    fighter = None
                db.execute(
                    "insert into stg_participants values (?, ?, ?, ?)",
                    (fight, side, fighter, "W" if side == 1 else "L"),
                )
                for n in (1, 2):
                    if n == 2 and side == 1 and fight == "missing":
                        continue
                    audit = "legacy" if "legacy" in fight else "matched"
                    seconds = 300
                    if n == 2 and fight == "finish":
                        seconds = 167
                    if side == 2 and n == 2:
                        audit = {"unsafe": "flagged", "unverified": "unaudited"}.get(fight, audit)
                        seconds = {"unequal": 200, "zero": 0}.get(fight, seconds)
                    db.execute(
                        "insert into stg_rounds (fight_id, side, round_no, seconds, audit_status, head_landed) "
                        "values (?, ?, ?, ?, ?, ?)",
                        (fight, side, n, seconds, audit, 6),
                    )
        db.execute("insert into stg_decisions values ('scored', 'Decision - Split', 1, 1)")
        for j in ("A", "B", "C"):
            for n in (1, 2):
                db.execute(
                    "insert into stg_judge_rounds values ('scored', ?, ?, ?, ?, 'fixture')",
                    (j, n, 9 if j == "C" else 10, 10 if j == "C" else 9),
                )
        projections(db)

    def test_java_order_paired_rounds_and_partial_time(self):
        cursor = self.db.execute(
            "select * from fct_java_input order by date,fight_id,round_no,side"
        )
        self.assertEqual([c[0] for c in cursor.description], JAVA)
        data = [dict(zip(JAVA, row)) for row in cursor]
        self.assertEqual(
            [r["fight_id"] for r in data], ["legacy"] * 4 + ["finish"] * 4 + ["scored"] * 4
        )
        self.assertEqual(
            [r["seconds"] for r in data if r["fight_id"] == "finish"], [300, 300, 167, 167]
        )
        self.assertTrue(all(r["head_landed"] == 6 and r["head_attempted"] is None for r in data))

    def test_frontend_grains(self):
        for table, expected in [
            ("mart_fighter_history", 6),
            ("mart_decisions", 1),
            ("mart_rounds", 4),
            ("mart_judge_rounds", 6),
        ]:
            self.assertEqual(
                self.db.execute(f"select count(*) from {table}").fetchone(), (expected,)
            )
        for name in (
            "decision_membership",
            "panel_completeness",
            "java_grain",
            "record_keys",
            "decision_winners",
        ):
            self.assertEqual(self.db.execute(model_sql("tests/" + name)).fetchall(), [])

    def test_partial_panel_rejected_and_unavailable_retained(self):
        self.db.execute("delete from stg_judge_rounds where judge = 'A' and round_no=1")
        check = model_sql("tests/panel_completeness")
        self.assertEqual(self.db.execute(check).fetchall(), [("scored",)])
        self.db.execute("delete from stg_judge_rounds")
        self.db.execute("update stg_decisions set cards_available=0")
        self.assertEqual(self.db.execute(check).fetchall(), [])
        self.assertEqual(
            self.db.execute("select cards_available from mart_decisions").fetchall(), [(0,)]
        )
        self.assertEqual(self.db.execute("select count(*) from mart_judge_rounds").fetchone(), (0,))

    def test_decision_membership(self):
        self.db.execute("delete from stg_decisions")
        self.assertEqual(
            self.db.execute(model_sql("tests/decision_membership")).fetchall(), [("scored",)]
        )

    # Each invalid dimension must remove the entire bout, including its good rows.
    def eligible(self, fight):
        return self.db.execute(
            "SELECT count(*) FROM fct_java_input WHERE fight_id=?", (fight,)
        ).fetchone()[0]

    def test_no_identifier(self):
        self.assertEqual(self.eligible("unlinked"), 0)

    def test_same_identifier(self):
        self.assertEqual(self.eligible("namesake"), 0)

    def test_missing_corner(self):
        self.assertEqual(self.eligible("missing"), 0)

    def test_flagged(self):
        self.assertEqual(self.eligible("unsafe"), 0)

    def test_mismatched_durations(self):
        self.assertEqual(self.eligible("unequal"), 0)

    def test_unverified(self):
        self.assertEqual(self.eligible("unverified"), 0)

    def test_zero(self):
        self.assertEqual(self.eligible("zero"), 0)

    def test_legacy_cutoff(self):
        self.assertEqual(self.eligible("modern_legacy"), 0)

    def test_legacy_allowed(self):
        self.assertEqual(self.eligible("legacy"), 4)

    def test_finish_is_history_only(self):
        self.assertEqual(self.eligible("finish"), 4)
        self.assertFalse(
            self.db.execute("SELECT * FROM mart_rounds WHERE fight_id='finish'").fetchall()
        )


if __name__ == "__main__":
    unittest.main()
