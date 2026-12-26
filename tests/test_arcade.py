"""Exercise the arcade against the published, read-only local snapshot."""

from collections import defaultdict
import unittest
from fastapi.testclient import TestClient
from api.server import create_app, RUNTIME
from api.store import snapshot


class Arcade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(
            create_app(dashboard_only=True),
            base_url="http://127.0.0.1:8442",
            client=("127.0.0.1", 50000),
        )
        cls.addClassCleanup(cls.client.close)

    def test_local_assets(self):
        for path in (
            "/",
            "/classic",
            "/arena.png",
            "/arena-mobile.png",
            "/art.js",
            "/arcade.css",
            "/arcade.js",
            "/press.ttf",
            "/pixel.ttf",
        ):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        for path in (
            "/archive/portrait/token",
            "/archive/portrait/not-a-fighter",
            "/arcade.py",
            "/archive/weights",
            "/api/v1/fighters",
        ):
            self.assertEqual(self.client.get(path).status_code, 404, path)
        self.assertEqual(self.client.post("/archive/roster").status_code, 405)
        self.assertEqual(self.client.get("/archive/boards?year=2011").status_code, 422)

    def test_annual_elo_against_full_history(self):
        with snapshot(RUNTIME / "serving.sqlite") as db:
            end = int(db.release["latest_event"][:4])
            events = iter(
                db.rows(
                    """SELECT f.date,h.division,h.fighter_id,h.after,p.result
              FROM history h JOIN fights f USING(fight_id)
              JOIN participants p USING(fight_id,fighter_id)
              WHERE h.division!='Other' ORDER BY f.date,f.fight_id""",
                    [],
                )
            )
            event = next(events, None)
            pools = defaultdict(dict)
            for year in range(2012, end + 1):
                while event and int(event["date"][:4]) <= year:
                    pool = pools[event["division"]]
                    key = event["fighter_id"]
                    count = pool.get(key, (0, 0))[1]
                    pool[key] = (event["after"], count + int(event["result"] != "NC"))
                    event = next(events, None)
                expected = []
                for div, pool in sorted(pools.items()):
                    eligible = sorted(((-r, k, n) for k, (r, n) in pool.items() if n >= 3))[:15]
                    for rank, (neg, key, count) in enumerate(eligible, 1):
                        expected.append(
                            dict(division=div, fighter_id=key, rating=-neg, bouts=count, rank=rank)
                        )
                data = (
                    self.client.get("/archive/boards", params=dict(year=year))
                    .raise_for_status()
                    .json()
                )
                self.assertEqual(data["items"], expected, year)
            actual = db.rows(
                """SELECT division,fighter_id,rating,bouts,rank FROM ratings
                              WHERE rank<=15 ORDER BY division,rank""",
                [],
            )
            self.assertEqual(data["items"], actual)

    def test_records_and_division_samples(self):
        people = self.client.get("/archive/roster").raise_for_status().json()["items"]
        with snapshot(RUNTIME / "serving.sqlite") as db:
            self.assertEqual(
                sum(f["w"] + f["l"] + f["d"] + f["nc"] for f in people),
                db.rows("SELECT count(*) AS n FROM participants", [])[0]["n"],
            )
            for name in ("Max Holloway", "Dustin Poirier"):
                key = next(f["id"] for f in people if f["name"] == name)
                form = (
                    self.client.get("/archive/form/" + key, params={"division": "Lightweight"})
                    .raise_for_status()
                    .json()
                )
                self.assertEqual(form["bouts"], db.statistics(key, "Lightweight")["bouts"])
                self.assertTrue(form["rounds"])
                self.assertTrue(
                    all(0 <= r["average"] <= 100 and r["samples"] > 0 for r in form["rounds"])
                )

    def test_find_versus(self):
        for search in ("Volkov vs Sergei", "Pavlovich vs. Volkov"):
            results = (
                self.client.get("/archive/fights", params=dict(search=search))
                .raise_for_status()
                .json()
            )
            self.assertIn("cd3bb8a2824fbf22", [f["fight_id"] for f in results["items"]])
