"""Build a release-matched, read-only laboratory cache before switching snapshots."""

from contextlib import closing
from collections import defaultdict
import csv
import random
import sqlite3
import subprocess


def write_rows(path, rows):
    with path.open("w", newline="") as fp:
        csv.writer(fp, delimiter="\t", lineterminator="\n").writerows(rows)


def prepare(db, folder):
    cards = defaultdict(str)
    for fight, r, a, b in db.execute("""SELECT fight_id,round_no,first,second FROM judge_rounds
            WHERE first IS NOT NULL AND second IS NOT NULL ORDER BY fight_id,round_no,judge"""):
        cards[fight, r] += str(1 if a > b else 2 if b > a else 0)
    meta = db.execute("""SELECT fight_id,event_id,winner_side,end_round
                     FROM fights JOIN verdicts USING(fight_id) ORDER BY fight_id""")
    write_rows(
        folder / "meta.tsv",
        (
            (fid, event, side, ";".join(cards[fid, r] or "-" for r in range(1, n + 1)))
            for fid, event, side, n in meta
        ),
    )
    write_rows(
        folder / "responses.tsv",
        db.execute("""SELECT substr(date,1,4),exposure,event_id,fighter_id,
        following-starting-mean_change FROM round_response JOIN fights USING(fight_id)
        JOIN participants USING(fight_id,side) WHERE n>=3 ORDER BY date,fight_id,round_no,side,exposure"""),
    )


def blind_sample(rows):
    # Disjoint sequential samples. Oversampling disagreements prevents population claims.
    rng = random.Random(41573)
    rest = sorted(rows)
    sample = []
    for eligible in (
        lambda r: r[1] == "Decision - Unanimous",
        lambda r: r[1] != "Decision - Unanimous",
        lambda r: r[2] != r[3],
        lambda r: r[2] == r[3],
    ):
        group = [r for r in rest if eligible(r)]
        picks = rng.sample(group, min(25, len(group)))
        sample.extend((r[0], rng.choice([1, 2])) for r in picks)
        taken = {r[0] for r in picks}
        rest = [r for r in rest if r[0] not in taken]
    rng.shuffle(sample)
    return sample


def cache(db, out, work, release):
    out.executescript("""
        CREATE TABLE metadata(release TEXT);
        CREATE TABLE cases_meta(fight_id TEXT PRIMARY KEY,day TEXT,division TEXT,method TEXT,
          official INTEGER,red TEXT,blue TEXT);
        CREATE TABLE calls(phase TEXT,mask INTEGER,fight_id TEXT,side INTEGER,baseline INTEGER,
          sensitive INTEGER,matched INTEGER,cards INTEGER,PRIMARY KEY(phase,mask,fight_id)) WITHOUT ROWID;
        CREATE TABLE intervals(kind TEXT,item TEXT,n INTEGER,clusters INTEGER,gain REAL,low REAL,high REAL,
          PRIMARY KEY(kind,item));
        CREATE TABLE alerts(id TEXT PRIMARY KEY,kind TEXT,mask INTEGER,n INTEGER,delta REAL,detail TEXT);
        CREATE TABLE blind(id INTEGER PRIMARY KEY,fight_id TEXT UNIQUE,first_side INTEGER);
    """)
    out.execute("INSERT INTO metadata VALUES (?)", (release,))
    out.executemany(
        "INSERT INTO cases_meta VALUES (?,?,?,?,?,?,?)",
        db.execute("""
        SELECT f.fight_id,date,division,method,CASE WHEN a.result='W' THEN 1 WHEN b.result='W' THEN 2 ELSE 0 END,
        x.name,y.name FROM fights f JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
        JOIN participants b ON b.fight_id=f.fight_id AND b.side=2 JOIN fighters x ON x.fighter_id=a.fighter_id
        JOIN fighters y ON y.fighter_id=b.fighter_id WHERE f.decision=1 ORDER BY f.fight_id"""),
    )
    for table in ("calls", "intervals", "alerts"):
        with (work / (table + ".tsv")).open() as fp:
            records = csv.reader(fp, delimiter="\t", quoting=csv.QUOTE_NONE)
            names = next(records)
            if names != [r[1] for r in out.execute("pragma table_info(" + table + ")")]:
                raise ValueError("Apex schema mismatch " + table)
            out.executemany(
                "INSERT INTO " + table + " VALUES (" + ",".join("?" for _ in names) + ")",
                (tuple(v or None for v in row) for row in records),
            )
    out.execute("""CREATE TABLE summary AS SELECT phase, mask, count(*) n,sum(side=official) hits,
        sum(baseline=official) base,sum(side!=baseline) changed,sum(sensitive) sensitive,
        sum(side=official AND baseline!=official) resolved,sum(side!=official AND baseline=official) introduced,
        sum(matched) matched,sum(cards) cards FROM calls JOIN cases_meta USING(fight_id) GROUP BY phase,mask""")
    out.execute("CREATE UNIQUE INDEX summary_key ON summary(phase,mask)")
    actual = {
        r[0]
        for r in out.execute(
            "SELECT fight_id FROM calls WHERE phase='archive' AND mask=63 AND sensitive=1"
        )
    }
    expected = {
        r[0]
        for r in db.execute(
            "SELECT DISTINCT fight_id FROM round_leverage WHERE fight_change=1 AND factor!='control_seconds'"
        )
    }
    if expected != actual:
        raise ValueError("Apex one-unit audit failed")
    sample = blind_sample(
        out.execute("""SELECT fight_id,method,official,side FROM cases_meta
        JOIN calls USING(fight_id) WHERE phase='archive' AND mask=63""")
    )
    out.executemany("INSERT INTO blind(fight_id,first_side) VALUES (?,?)", sample)
    if out.execute("PRAGMA quick_check").fetchone()[0] != "ok":
        raise ValueError("Invalid Apex cache")


def generate(db, work, release, java):
    folder = work / "lab"
    folder.mkdir()
    prepare(db, folder)
    subprocess.run(
        [
            java,
            "-Xmx512m",
            "-cp",
            str(work / "classes"),
            "ApexMonitor",
            str(work / "input.tsv"),
            str(folder),
        ],
        check=True,
        timeout=240,
    )
    with closing(sqlite3.connect(work / "apex.sqlite")) as out, out:
        cache(db, out, folder, release)
    import shutil

    shutil.rmtree(folder)
