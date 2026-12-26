"""Import public UFC scorecards via Fight Canon's daily Parquet release.

Original sources are MMA Decisions and UFC.com. Only complete three-judge
panels with matching UFCStats identities, totals and outcomes are published.
See https://github.com/jadevit/fight-canon-db for source and schema notes.
"""

import argparse
import datetime
import json
import re
import sqlite3
import subprocess
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = ROOT / "scorecards.sqlite"
CONFIG = "https://fightcanon.com/db/config.json"
TABLES = ("judge_scores", "fight_aliases", "fighter_aliases", "fights", "events")


def download(url):
    return subprocess.check_output(
        ["curl", "-fsSL", "--proto", "=https", "--max-time", "90", "--retry", "2", url]
    )


def read_release():
    import duckdb

    build = json.loads(download(CONFIG))["build"]
    if not re.fullmatch("[a-f0-9]{12,64}", build):
        raise ValueError("Unexpected Fight Canon build identifier")
    url = f"https://db.fightcanon.com/{build}/"
    with tempfile.TemporaryDirectory() as tmp, closing(duckdb.connect()) as db:
        for table in TABLES:
            file = Path(tmp) / (table + ".parquet")
            file.write_bytes(download(url + file.name))
            db.read_parquet(str(file)).create_view(table)
        rows = db.execute("""
            SELECT a.source_id, e.date, p.source_id, s.judge, s.round, s.score, s.source
            FROM judge_scores s JOIN fights f USING(fight_id) JOIN events e USING(event_id)
            JOIN fight_aliases a ON s.fight_id=a.fight_id AND a.source='ufcstats'
            LEFT JOIN (SELECT fighter_id, min(source_id) source_id FROM fighter_aliases
                       WHERE source='ufcstats' GROUP BY fighter_id HAVING count(DISTINCT source_id)=1) p
              ON s.fighter_id=p.fighter_id
        """).fetchall()
    return build, rows


def validate(bout, rows):
    date, n, a, b, result, details = bout
    if not a or not b or a == b:
        raise ValueError("unlinked fighter")
    cards = defaultdict(dict)
    sources = set()
    for day, fighter, judge, rnd, score, source in rows:
        if str(day) != date or fighter not in (a, b):
            raise ValueError("date or fighter mismatch")
        if not judge or not judge.strip() or not isinstance(score, int) or not 1 <= score <= 10:
            raise ValueError("missing judge or invalid score")
        key = rnd, fighter
        if key in cards[judge.strip()] or not 1 <= rnd <= n:
            raise ValueError("duplicate or invalid round")
        cards[judge.strip()][key] = score
        sources.add(source)
    if len(sources) != 1 or not sources <= {"mmadecisions", "ufc.com"}:
        raise ValueError("unknown or mixed sources")
    if len(cards) != 3 or any(len(card) != 2 * n for card in cards.values()):
        raise ValueError("incomplete panel")
    # UFCStats details often list the lower score first even when side one won.
    # Match the multiset of totals, then separately verify the vote and orientation.
    official = sorted(
        sorted((int(x), int(y))) for x, y in re.findall(r"(\d+)\s*-\s*(\d+)", details or "")
    )
    totals = []
    output = []
    for judge, card in cards.items():
        pairs = [(card[r, a], card[r, b]) for r in range(1, n + 1)]
        totals.append(tuple(map(sum, zip(*pairs))))
        output.extend((judge, r, x, y, next(iter(sources))) for r, (x, y) in enumerate(pairs, 1))
    if official and sorted(map(sorted, totals)) != official:
        raise ValueError("card totals mismatch")
    vote = (
        "W"
        if sum(x > y for x, y in totals) >= 2
        else "L"
        if sum(x < y for x, y in totals) >= 2
        else "D"
    )
    if vote != result:
        raise ValueError("vote mismatch")
    return output


def sync(since="1993-01-01", decisions=ROOT / "ufc.sqlite", store=STORE, *, release=None):
    build, rows = read_release() if release is None else release
    panels = defaultdict(list)
    for fid, *row in rows:
        panels[fid].append(row)
    accepted, skipped, problems = [], Counter(), []
    with closing(sqlite3.connect(decisions.as_uri() + "?mode=ro", uri=True)) as db:
        bouts = db.execute(
            """SELECT f.fight_id, e.date, f.end_round, a.fighter_id, b.fighter_id,
                              a.result, f.details FROM fights f JOIN events e USING(event_id)
                              JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
                              JOIN participants b ON b.fight_id=f.fight_id AND b.side=2
                              WHERE e.date>=?""",
            (since,),
        ).fetchall()
    for fid, *bout in bouts:
        if fid not in panels:
            skipped["no card"] += 1
            continue
        try:
            panel = validate(bout, panels[fid])
        except ValueError as err:
            skipped[str(err)] += 1
            problems.append((fid, str(err), json.dumps(panels[fid], default=str)))
            continue
        accepted.extend((fid, *row) for row in panel)
    if not accepted:
        raise ValueError("No valid cards. Previous scorecard database preserved.")
    with closing(sqlite3.connect(store, timeout=30)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS judge_rounds(
            fight_id TEXT NOT NULL, judge TEXT NOT NULL, round_no INTEGER NOT NULL,
            first INTEGER NOT NULL, second INTEGER NOT NULL, source TEXT NOT NULL,
            PRIMARY KEY(fight_id,judge,round_no))""")
        db.execute(
            "CREATE TABLE IF NOT EXISTS release(build TEXT, since TEXT, refreshed TEXT, skipped TEXT)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS rejected(fight_id TEXT PRIMARY KEY, reason TEXT, observations TEXT)"
        )
        db.execute("DELETE FROM rejected")
        db.executemany("INSERT INTO rejected VALUES(?,?,?)", problems)
        db.execute("DELETE FROM judge_rounds")
        db.executemany("INSERT INTO judge_rounds VALUES (?,?,?,?,?,?)", accepted)
        db.execute("DELETE FROM release")
        db.execute(
            "INSERT INTO release VALUES(?,?,datetime('now'),?)", (build, since, json.dumps(skipped))
        )
    print(
        f"Fight Canon {build}: {len(bouts) - sum(skipped.values())}/{len(bouts)} complete panels, "
        f"{len(accepted)} judge-rounds. Skipped {dict(skipped)}",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--since", default="1993-01-01", help="Inclusive date for the full replacement snapshot"
    )
    parser.add_argument("--watch", action="store_true", help="Repeat weekly while running")
    args = parser.parse_args()
    since = datetime.date.fromisoformat(args.since).isoformat()
    while True:
        try:
            sync(since)
        except Exception as error:
            if not args.watch:
                raise
            print(f"Scorecard update failed: {error}", flush=True)
        if not args.watch:
            break
        time.sleep(7 * 86400)
