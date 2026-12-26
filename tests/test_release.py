from contextlib import closing
import csv, sqlite3, subprocess, tempfile, unittest
from decimal import Decimal
from pathlib import Path
from pipeline.build import java_bin
from pipeline.contract import RUN, ROOT, METRICS, canonical, seconds
from pipeline.stat_archives import LANDED, KEYS
from pipeline.s3 import verify, current, put


class LocalRelease(unittest.TestCase):
    def test_dimensions(self):
        self.assertEqual(canonical("UFC Women's Bantamweight Title Bout"), "Women's Bantamweight")
        self.assertEqual(canonical("Light Heavyweight Bout"), "Light Heavyweight")
        self.assertEqual(seconds("5 Rnd (5-5-5-5-5)", 5, "4:59", 5), 299)

    def test_landed_calibration(self):
        # Reconstruct the reference weights independently from whole-fight SQL totals.
        with closing(
            sqlite3.connect((RUN / "stats/landed.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            db.row_factory = sqlite3.Row
            history = db.execute("""SELECT * FROM fight_totals
                WHERE eligible=1 AND decision=1 AND result IN ('W','L') AND date<'2024-01-01'
                ORDER BY fight_id,side""").fetchall()
        with (current() / "private/weights.tsv").open() as file:
            rows = list(csv.DictReader(file, delimiter="\t"))
        self.assertCountEqual([row["factor"] for row in rows], LANDED)
        excess = []
        for row in rows:
            name = row["factor"]
            matched = [
                (a[name] > b[name]) == (a["result"] == "W")
                for a, b in zip(history[::2], history[1::2])
                if a[name] is not None and b[name] is not None and a[name] != b[name]
            ]
            wins, n = sum(matched), len(matched)
            self.assertEqual((int(row["wins"]), int(row["comparisons"])), (wins, n), name)
            rate = round(Decimal(10000 * wins) / n) if n else 0
            self.assertEqual(Decimal(row["percent"]) * 100, rate, name)
            excess.append(max(rate - 4500, 0))
        selected = sorted(range(len(rows)), key=excess.__getitem__, reverse=True)[:16]
        total = sum(excess[i] for i in selected)
        cents = [(10000 * x) // total if i in selected else 0 for i, x in enumerate(excess)]
        priority = sorted(sorted(selected), key=lambda i: (10000 * excess[i]) % total, reverse=True)
        for i in priority[: 10000 - sum(cents)]:
            cents[i] += 1
        self.assertEqual([Decimal(row["points"]) * 100 for row in rows], cents)

    def test_round_curves(self):
        # Independent reconstruction from recorded full rounds, including rounds before a finish.
        from math import ceil

        private = current() / "private"
        with (private / "weights.tsv").open() as f:
            weights = list(csv.DictReader(f, delimiter="\t"))
        with (private / "curves.tsv").open() as f:
            curves = list(csv.DictReader(f, delimiter="\t"))
        self.assertEqual(len(curves), 6)
        self.assertEqual(sum(Decimal(r["points"]) for r in curves), 100)
        with closing(
            sqlite3.connect((RUN / "stats/landed.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            for row in curves:
                name = row["factor"]
                sources = [r for r in weights if r["category"] == name]
                self.assertEqual(len(sources), 7 if name == "significant_landed" else 1)
                self.assertEqual(sum(Decimal(r["points"]) for r in sources), Decimal(row["points"]))
                self.assertIn(
                    name,
                    [
                        "significant_landed",
                        "other_landed",
                        "knockdowns",
                        "control_seconds",
                        "takedowns_landed",
                        "reversals",
                    ],
                )
                column = "total_landed-significant_landed" if name == "other_landed" else name
                data = db.execute(f"""SELECT {column} FROM fighter_rounds
                    WHERE eligible=1 AND seconds=300 AND date<'2024-01-01' AND ({column})>0
                    ORDER BY 1""").fetchall()
                self.assertEqual(len(data), int(row["positive_rounds"]))
                self.assertEqual(
                    data[ceil(0.999 * len(data)) - 1][0], float(row["reference_90_per_5min"])
                )
        with closing(
            sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            missing = db.execute("""SELECT 1 FROM scores s LEFT JOIN round_credits c USING(fight_id,round_no,side)
                GROUP BY s.fight_id,s.round_no,s.side
                HAVING count(c.points)=0 OR abs(sum(c.points)-s.score)>1e-8 LIMIT 1""").fetchone()
            self.assertIsNone(missing)

    def test_replay_without_attempts(self):
        # Run all history again with every attempt blank, including submissions.
        release = current()
        expected = release / "private"
        with (expected / "weights.tsv").open() as file:
            factors = list(csv.DictReader(file, delimiter="\t"))
        active = [r for r in factors if Decimal(r["points"]) > 0]
        self.assertLessEqual(len(active), 16)
        self.assertTrue(all(Decimal(r["percent"]) > 45 for r in active))
        self.assertEqual(sum(Decimal(r["points"]) for r in factors), 100)
        with tempfile.TemporaryDirectory(dir=RUN) as directory:
            tmp = Path(directory)
            stripped = tmp / "no_attempts.tsv"
            with (release / "input.tsv").open() as source, stripped.open("w") as dest:
                rows = csv.reader(source, delimiter="\t")
                out = csv.writer(dest, delimiter="\t", lineterminator="\n")
                fields = next(rows)
                out.writerow(fields)
                drop = [i for i, f in enumerate(fields) if "attempt" in f]
                self.assertEqual(len(drop), 10)
                for row in rows:
                    for i in drop:
                        row[i] = ""
                    out.writerow(row)
            subprocess.run(
                [java_bin("javac"), "-d", tmp, *sorted((ROOT / "engine").glob("*.java"))],
                check=True,
            )
            subprocess.run([java_bin("java"), "-cp", tmp, "Main", stripped, tmp], check=True)
            for name in (
                "weights.tsv",
                "curves.tsv",
                "scores.tsv",
                "round_credits.tsv",
                "verdicts.tsv",
                "history.tsv",
                "ratings.tsv",
            ):
                self.assertTrue((tmp / name).read_bytes() == (expected / name).read_bytes(), name)

            def performances(folder):
                with (folder / "careers.tsv").open() as file:
                    return [line.split("\t")[:5] for line in file]

            self.assertEqual(performances(tmp), performances(expected))

    def test_stat_archives(self):
        folder = RUN / "stats"
        self.assertEqual(folder.resolve(), (current() / "data").resolve())
        with closing(sqlite3.connect(":memory:", uri=True)) as db:
            for label, name in [("raw", "rounds"), ("clean", "landed"), ("base", "fights")]:
                db.execute(
                    f"ATTACH DATABASE ? AS {label}",
                    ((folder / (name + ".sqlite")).as_uri() + "?mode=ro",),
                )
            for label, metrics in [("raw", METRICS), ("clean", LANDED)]:
                columns = [c[1] for c in db.execute(f"PRAGMA {label}.table_info(rounds)")]
                self.assertEqual(columns, KEYS + metrics)
                self.assertFalse(
                    db.execute(f"""SELECT fight_id,side FROM base.participants
                    EXCEPT SELECT fight_id,side FROM {label}.fight_totals""").fetchone()
                )
                self.assertFalse(
                    db.execute(f"""SELECT 1 FROM {label}.fight_totals
                    WHERE rounds_recorded=0 AND (seconds IS NOT NULL OR significant_landed IS NOT NULL)""").fetchone()
                )
                self.assertTrue(
                    db.execute(f"""SELECT 1 FROM {label}.fight_totals WHERE
                    fight_id='cf5e8f98159c3971' AND decision=0 AND significant_landed IS NOT NULL""").fetchone()
                )
            self.assertFalse(
                db.execute(
                    "SELECT 1 FROM clean.sqlite_master WHERE lower(sql) LIKE '%attempt%'"
                ).fetchone()
            )
            for view in ("rounds", "fighter_rounds", "fight_totals"):
                fields = ",".join(r[1] for r in db.execute(f"PRAGMA clean.table_info({view})"))
                for a, b in [("raw", "clean"), ("clean", "raw")]:
                    self.assertFalse(
                        db.execute(f"""SELECT {fields} FROM {a}.{view}
                        EXCEPT SELECT {fields} FROM {b}.{view} LIMIT 1""").fetchone(),
                        view,
                    )

    def test_only_s3_and_manifest_last(self):
        class Fake:
            def __init__(self):
                self.calls = []

            def put_object(self, **kwargs):
                self.calls.append(kwargs)

        objects = verify(current())
        test = Fake()
        put(test, {x: x for x, _, _ in objects}, objects)
        self.assertEqual(7, len(test.calls))
        self.assertTrue(test.calls[-1]["Key"].endswith("/manifest.json"))
        self.assertEqual(len({x["Bucket"] for x in test.calls}), 3)
        for x in test.calls:
            self.assertEqual(x["IfNoneMatch"], "*")
            self.assertEqual(x["ServerSideEncryption"], "AES256")

    def test_archives(self):
        with closing(
            sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)
        ) as db:
            self.assertEqual(
                db.execute(
                    "select count(*) from verdicts join fights using(fight_id) where decision=0"
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                db.execute(
                    "select count(*) from ratings where rank is not null and bouts<3"
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                db.execute(
                    "select count(*) from history where fight_id='cf5e8f98159c3971' and division='ALL'"
                ).fetchone()[0],
                2,
            )
            self.assertEqual(
                db.execute(
                    "select count(*) from rounds where fight_id='cf5e8f98159c3971'"
                ).fetchone()[0],
                0,
            )
            self.assertEqual(
                db.execute(
                    "select count(*) from scores where fight_id='5c3c4bcc6c746ca0'"
                ).fetchone()[0],
                6,
            )
            self.assertFalse(
                db.execute(
                    "select name from sqlite_master where name like '%weight%' or name like '%breakdown%'"
                ).fetchall()
            )
            self.assertTrue(db.execute("select count(*) from rounds").fetchone()[0] > 0)
