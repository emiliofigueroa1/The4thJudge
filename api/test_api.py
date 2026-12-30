"""Offline contract checks. Uses only a throwaway SQL fixture."""

import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest
from fastapi.testclient import TestClient
from .server import create_app
from .store import snapshot


class ReadApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        run = Path(temporary.name)
        cls.db = run / "serving.sqlite"
        (run / "token").write_text("A" * 48)
        db = sqlite3.connect(cls.db)
        db.executescript("""
        CREATE TABLE metadata(key,value);
        INSERT INTO metadata VALUES ('release_id','demo'),('latest_event','2020-01-01');
        CREATE TABLE fighters(fighter_id,name,nickname,dob,height,reach,stance,hidden);
        INSERT INTO fighters VALUES ('a','One','Nick',null,null,null,null,'DO_NOT_SHOW'),
                                    ('b','Two',null,null,null,null,null,'DO_NOT_SHOW');
        CREATE TABLE fights(fight_id,event_id,event,date,division,method,end_round,end_time,referee,decision);
        INSERT INTO fights VALUES ('d','e','Card: Red vs. Blue','2020-01-01','Flyweight','Decision - Split',1,'5:00',null,1),
                                 ('f','z','Card two','2018-04-05','Flyweight','KO/TKO',1,'1:02',null,0);
        CREATE TABLE participants(fight_id,side,fighter_id,result);
        INSERT INTO participants VALUES ('d',1,'a','W'),('d',2,'b','L'),('f',1,'a','L'),('f',2,'b','W');
        CREATE TABLE rounds(fight_id,side,round_no,seconds,knockdowns,submission_attempts,reversals,control_seconds,
        significant_landed,significant_attempted,total_landed,total_attempted,takedowns_landed,takedowns_attempted,
        head_landed,head_attempted,body_landed,body_attempted,leg_landed,leg_attempted,distance_landed,distance_attempted,
        clinch_landed,clinch_attempted,ground_landed,ground_attempted);
        INSERT INTO rounds(fight_id,side,round_no,seconds) VALUES ('d',1,1,300),('d',2,1,300);
        CREATE TABLE judge_rounds(fight_id,judge,round_no,first,second,source);
        CREATE TABLE scores(fight_id,round_no,side,fighter_id,score,weights);
        INSERT INTO scores VALUES ('d',1,1,'a',32,'DO_NOT_SHOW'),('d',1,2,'b',27,'DO_NOT_SHOW'),
         ('d',0,1,'a',80,'DO_NOT_SHOW');
        CREATE TABLE verdicts(fight_id,rounds_a,rounds_b,ties,winner_side);
        INSERT INTO verdicts VALUES ('d',1,0,0,1);
        CREATE TABLE ratings(fighter_id,division,rating,bouts,provisional,rank);
        INSERT INTO ratings VALUES ('a','ALL',1500,4,0,1),('b','ALL',1510,1,1,null);
        CREATE TABLE history(fight_id,fighter_id,division,before,after);
        INSERT INTO history VALUES ('d','a','ALL',1485,1500);
        CREATE TABLE careers(fighter_id,division,bouts,seconds,performance,significant_landed_per_minute,
                     significant_accuracy,takedowns_per_15,knockdowns_per_15,control_per_15);
        INSERT INTO careers(fighter_id,division,bouts) VALUES ('a','ALL',2);
        CREATE TABLE division_stats(division,metric,n,mean,p25,median,p75);
        INSERT INTO division_stats VALUES ('Flyweight','knockdowns',2,0,0,0,0);
        """)
        db.close()
        cls.client = TestClient(create_app(run), base_url="https://127.0.0.1:8443")
        cls.addClassCleanup(cls.client.close)
        cls.auth = {"Authorization": "Bearer " + "A" * 48}

    def get(self, path, code=200):
        reply = self.client.get("/api/v1/" + path, headers=self.auth)
        self.assertEqual(reply.status_code, code, reply.text[:160])
        self.assertNotIn("DO_NOT_SHOW", reply.text)
        self.assertEqual(reply.headers["Cache-Control"], "no-store")
        if code == 200:
            self.assertEqual(reply.headers["X-Release-ID"], "demo")
        return reply.json()

    def test_all_routes(self):
        reply = self.client.get("/openapi.json", headers=self.auth)
        self.assertEqual(reply.status_code, 200)
        paths = reply.json()["paths"]
        self.assertEqual(len(paths), 13)
        for path, ops in paths.items():
            self.assertEqual(list(ops), ["get"])
            self.assertTrue(ops["get"]["security"])
            self.get(
                path.removeprefix("/api/v1/").format(
                    fight_id="d", fighter_id="a", division="Flyweight"
                )
            )

    def test_local_dashboard(self):
        with tempfile.TemporaryDirectory() as folder:
            # The browser service should run from the database alone.
            run = Path(folder)
            (run / "serving.sqlite").write_bytes(self.db.read_bytes())
            app = create_app(run, dashboard_only=True)
            url = "http://127.0.0.1:8442"
            with TestClient(app, base_url=url, client=("127.0.0.1", 50000)) as browser:
                home = browser.get("/")
                self.assertEqual(home.status_code, 200)
                self.assertNotIn('type="password"', home.text)
                self.assertNotIn("Authorization", browser.get("/screen.js").text)
                for path in (
                    "fights",
                    "fights/d/rounds",
                    "fights/d/judges",
                    "fights/d/statistical-scorecard",
                    "rankings",
                    "openapi.json",
                ):
                    response = browser.get("/archive/" + path)
                    self.assertEqual(response.status_code, 200, path)
                    self.assertNotIn("DO_NOT_SHOW", response.text)
                for path in (
                    "/archive/fighters",
                    "/archive/fights/d/scorecards",
                    "/api/v1/fights",
                    "/openapi.json",
                ):
                    self.assertEqual(browser.get(path, headers=self.auth).status_code, 404)
                for headers in (
                    {"Origin": "https://outside.invalid"},
                    {"Host": "outside.invalid"},
                    {"Sec-Fetch-Site": "cross-site"},
                    {"Sec-Fetch-Site": "same-site"},
                ):
                    self.assertEqual(
                        browser.get("/archive/fights", headers=headers).status_code, 403
                    )
                self.assertEqual(browser.post("/archive/fights").status_code, 405)
            with TestClient(app, base_url=url, client=("192.0.2.1", 50000)) as outside:
                self.assertEqual(outside.get("/archive/fights").status_code, 403)
        with TestClient(
            self.client.app, base_url="https://127.0.0.1:8443", client=("127.0.0.1", 50000)
        ) as secure:
            self.assertEqual(secure.get("/archive/fights").status_code, 200)
            self.assertEqual(secure.get("/api/v1/fights").status_code, 401)
            self.assertEqual(secure.get("/openapi.json").status_code, 401)

    def test_boundary(self):
        before = hashlib.sha256(self.db.read_bytes()).digest()
        self.assertEqual(self.client.get("/openapi.json").status_code, 401)
        self.assertEqual(self.client.get("/api/v1/fighters?token=" + "A" * 48).status_code, 401)
        self.assertEqual(self.client.get("http://127.0.0.1:8443/").status_code, 403)
        self.assertEqual(
            self.client.get("/", headers={"Origin": "https://outside.invalid"}).status_code, 403
        )
        self.assertEqual(self.client.get("/", headers={"Host": "host.invalid"}).status_code, 403)
        for method in ("HEAD", "POST", "DELETE", "PATCH", "PUT", "OPTIONS"):
            self.assertEqual(
                self.client.request(method, "/api/v1/fights", headers=self.auth).status_code, 405
            )
        for path in ("models", "scale", "weights", "edit", "matchup"):
            self.get(path, 404)
        self.get("fighters?limit=101", 422)
        self.get("fighters?offset=-1", 422)
        self.assertEqual(self.get("fighters?search=%27%20OR%201%3D1")["total"], 0)
        with snapshot(self.db) as store:
            with self.assertRaises(sqlite3.OperationalError):
                store.db.execute("DELETE FROM fighters")
        self.assertEqual(before, hashlib.sha256(self.db.read_bytes()).digest())

    def test_event_title_and_matchup_search(self):
        # The fixture decision features One and Two on the undercard, not Red and Blue.
        for query in ("Card: Red vs. Blue", "One vs Two", "Two vs. One"):
            with self.subTest(query=query):
                self.assertEqual(self.get("fights?search=" + query)["total"], 1)
        self.assertEqual(self.get("fights?search=Red vs. Blue")["total"], 0)

    def test_scope(self):
        self.assertEqual(self.get("fighters/a/fights")["total"], 2)
        self.assertEqual(self.get("fighters/a/fights?limit=1")["next_offset"], 1)
        self.assertEqual(self.get("fights?search=One")["total"], 1)
        for suffix in ("", "/judges", "/rounds", "/scorecards", "/statistical-scorecard"):
            self.get("fights/f" + suffix, 404)
        self.assertEqual(self.get("fights/d/scorecards")["status"], "unavailable")
        self.assertEqual(self.get("fights/d/statistical-scorecard")["verdict"]["winner_side"], 1)
        self.get("fights/d/rounds?round=2", 404)
        self.assertEqual(self.get("rankings")["total"], 1)
        self.assertEqual(self.get("rankings?include_provisional=true")["total"], 2)

    # Exercise the real routing stack with an isolated two-bout fixture. GET is the only API method.
    def test_authentication_required(self):
        self.assertEqual(self.client.get("/api/v1/fights").status_code, 401)

    def test_unknown_fighter(self):
        self.get("fighters/absent", 404)

    def test_missing_match(self):
        self.get("fights/absent", 404)

    def test_no_negative_limit(self):
        self.get("fighters?limit=-1", 422)

    def test_no_zero_page_size(self):
        self.get("fighters?limit=0", 422)

    def test_page_past_end(self):
        self.assertEqual(self.get("fighters?offset=500")["items"], [])

    def test_final_page(self):
        self.assertIsNone(self.get("fighters/a/fights?offset=1&limit=1")["next_offset"])

    def test_no_finish_score(self):
        self.get("fights/f/statistical-scorecard", 404)

    def test_draw_without_panel_not_invented(self):
        self.assertEqual(self.get("fights/d/scorecards")["status"], "unavailable")

    def test_missing_round(self):
        self.get("fights/d/rounds?round=4", 404)


if __name__ == "__main__":
    unittest.main()
