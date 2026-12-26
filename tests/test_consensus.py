"""No network. Scorecards are evidence, never labels supplied to the Java scorer."""

import unittest
from pipeline.sources.consensus import resolve, details, panel
from pipeline.contract import RUN
from api.store import snapshot

BOUT = ("id", "2025-01-01", "event", 3, "a", "b", "W", "One 27 - 30.Two 28 - 29.Three 29 - 28.")
DATA = {
    "One": [(10, 9)] * 3,
    "Two": [(9, 10), (10, 9), (10, 9)],
    "Three": [(10, 9), (9, 10), (9, 10)],
}
ROWS = [(j, i, x, y) for j, pairs in DATA.items() for i, (x, y) in enumerate(pairs, 1)]
RAW = [(*r, "mmadecisions") for r in ROWS]


class Compare(unittest.TestCase):
    def test_whole_panel_orientation_and_dissent(self):
        self.assertEqual(
            details(BOUT[-1], 3, 1), ([("One", 30, 27), ("Two", 29, 28), ("Three", 28, 29)], True)
        )
        chosen, info = resolve(BOUT, RAW, [], [])
        self.assertEqual(len(chosen), 9)
        self.assertEqual(info["status"], "compared")

    def test_swapped_judges_with_identical_overall_totals(self):
        bad = [({"One": "Two", "Two": "One"}.get(j, j), *row) for j, *row in RAW]
        selected, info = resolve(BOUT, bad, [], [])
        self.assertFalse(selected)
        self.assertEqual(info["status"], "review")
        self.assertIn("named judge scores differ", info["issues"])
        self.assertEqual(info["totals"][0]["judge"], "Card 1")

    def test_duplicate_source_and_different_rounds(self):
        direct = dict(url="https://mmadecisions.com/", rounds=ROWS)
        selected, info = resolve((*BOUT[:-1], ""), RAW, [direct], [])
        self.assertEqual(info["status"], "single_source")
        self.assertEqual(len(selected), 9)
        changed = [(j, 4 - n, x, y) for j, n, x, y in ROWS]
        selected, info = resolve(BOUT, RAW, [dict(direct, rounds=changed)], [])
        self.assertFalse(selected)
        self.assertEqual(info["status"], "review")

    def test_never_infer_rounds_or_draw_orientation(self):
        selected, info = resolve(BOUT, [], [], [])
        self.assertEqual((selected, info["status"], len(info["totals"])), ([], "totals_only", 3))
        self.assertEqual(
            resolve((*BOUT[:-2], "D", "A 29-28.B 28-29.C 28-28."), [], [], [])[1]["totals"], []
        )
        for rows in (ROWS[:-1], ROWS + [ROWS[0]], [("One", 1, 20, 9)] + ROWS[1:]):
            with self.assertRaises(ValueError):
                panel(rows, 3)

    def test_primary_sheet_resolves_bad_caption_only_when_identity_matches(self):
        caption = dict(
            winner_id="b", url="https://www.ufc.com/", totals=[[30, 27], [29, 28], [29, 28]]
        )
        self.assertFalse(resolve(BOUT, RAW, [], [caption])[0])
        sheet = dict(
            date=BOUT[1], event_id=BOUT[2], ids=["a", "b"], judges=DATA, url="https://ufc.com/"
        )
        chosen, info = resolve(BOUT, RAW, [], [caption], sheet)
        self.assertEqual(len(chosen), 9)
        self.assertIn("UFC.com caption winner differs", info["issues"])
        with self.assertRaises(ValueError):
            resolve(BOUT, RAW, [], [], dict(sheet, ids=["b", "a"]))

    def test_trilogy_on_published_snapshot(self):
        with snapshot(RUN / "serving.sqlite") as store:
            for meeting, (fid, winner, totals, rounds) in enumerate(
                [
                    ("0ccd2593c88209e4", "Merab Dvalishvili", [(45, 50)] * 3, [2] * 5),
                    (
                        "4a0db214d9721d6e",
                        "Petr Yan",
                        [(46, 49), (46, 49), (47, 48)],
                        [1, 2, 2, 2, 2],
                    ),
                    ("e262f5e588b149a6", "Petr Yan", [(48, 47)] * 3, [2, 2, 1, 1, 1]),
                ],
                1,
            ):
                f = store.decision(fid)
                self.assertEqual((f["meeting"], f["meetings"]), (meeting, 3))
                self.assertEqual(
                    f["first_name"] if f["first_result"] == "W" else f["second_name"], winner
                )
                j = store.evidence(fid, "judges")
                self.assertEqual(
                    sorted((r["first_total"], r["second_total"]) for r in j["items"]), totals
                )
                self.assertEqual(len(j["rounds"]), 15)
                self.assertEqual(j["evidence"]["status"], "sheet_reviewed")
                for n, side in enumerate(rounds, 1):
                    self.assertGreaterEqual(
                        sum(
                            (1 if r["first"] > r["second"] else 2) == side
                            for r in j["rounds"]
                            if r["round_no"] == n
                        ),
                        2,
                    )
