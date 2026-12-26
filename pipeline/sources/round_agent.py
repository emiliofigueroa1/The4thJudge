"""Compare post-2009 UFCStats mirror fighter-rounds with the local archive.

Run once with python3 round_agent.py or weekly with --watch. This is a
freshness and consistency check. The mirror is also the main collector's
bulk source, so agreement is not independent confirmation by a second feed.
"""

import argparse
import csv
import io
import json
import re
import sqlite3
import time
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone

from collector import ALL_DB, METRICS, PAIRS, ROOT, clean, fetch, link_id, values

STORE = ROOT / "round_stats.sqlite"
SINCE = "2010-01-01"
REVISION = "https://api.github.com/repos/Greco1899/scrape_ufc_stats/commits/main"
RAW = "https://raw.githubusercontent.com/Greco1899/scrape_ufc_stats/"
RESULTS = "EVENT,BOUT,OUTCOME,WEIGHTCLASS,METHOD,ROUND,TIME,TIME FORMAT,REFEREE,DETAILS,URL"
STATS = "EVENT,BOUT,ROUND,FIGHTER,KD,SIG.STR.,SIG.STR. %,TOTAL STR.,TD,TD %,SUB.ATT,REV.,CTRL,HEAD,BODY,LEG,DISTANCE,CLINCH,GROUND"


def records(text, header):
    reader = csv.reader(io.StringIO(text))
    if ",".join(next(reader)) != header:
        raise ValueError("Unexpected UFCStats mirror header")
    size = header.count(",") + 1
    for row in reader:
        if not row:
            continue
        if len(row) != size:
            raise ValueError("Invalid mirror row width")
        yield [clean(v) for v in row]


def metrics(row):
    if not re.fullmatch(r"\d+:[0-5]\d", row[12]):
        raise ValueError("missing or invalid control")
    for i in (4, 10, 11):
        if not re.fullmatch(r"\d+(?:\.0+)?", row[i]):
            raise ValueError("missing or invalid count")
    for i in (5, 7, 8, 13, 14, 15, 16, 17, 18):
        if not re.fullmatch(r"\d+ of \d+", row[i]):
            raise ValueError("missing or invalid pair")
    data = dict(zip(METRICS, values(row)))
    if data["control_seconds"] > 300:
        raise ValueError("control exceeds five minutes")
    for field in PAIRS:
        if data[field + "_landed"] > data[field + "_attempted"]:
            raise ValueError(field + " landed exceeds attempts")
    for suffix in ("_landed", "_attempted"):
        for parts in (("head", "body", "leg"), ("distance", "clinch", "ground")):
            if sum(data[k + suffix] for k in parts) != data["significant" + suffix]:
                raise ValueError("inconsistent significant strike totals")
    return tuple(data.values())


def audit(db, results, stats, source):
    # Read a consistent snapshot, and include a placeholder for every expected
    # fighter-round even when the local rounds table has a gap.
    fighters = {
        r[:2]: r[2:]
        for r in db.execute(
            """
        SELECT fight_id,side,fighter,end_round FROM fights
        JOIN events USING(event_id) JOIN participants USING(fight_id)
        WHERE date>=?""",
            (SINCE,),
        )
    }
    local = {
        r[:3]: r[3:]
        for r in db.execute("SELECT fight_id,side,round_no," + ",".join(METRICS) + " FROM rounds")
    }
    mapping = defaultdict(list)
    for row in records(results, RESULTS):
        mapping[tuple(row[:2])].append(link_id(row[-1]))
    remote = {}
    duplicates = set()
    errors = {}
    for row in records(stats, STATS):
        ids = mapping.get(tuple(row[:2]))
        if not ids or not row[2]:
            continue
        if len(ids) != 1:
            for fid in ids:
                errors[fid] = "ambiguous event and bout"
            continue
        fid = ids[0]
        if (fid, 1) not in fighters:
            continue
        sides = [s for s in (1, 2) if fighters.get((fid, s), [None])[0] == row[3]]
        rn = re.fullmatch(r"Round (\d+)", row[2])
        if len(sides) != 1 or not rn or not 1 <= int(rn[1]) <= fighters[fid, 1][1]:
            errors[fid] = "unmatched participant or round"
            continue
        key = fid, sides[0], int(rn[1])
        try:
            counts = metrics(row)
            if key in remote:
                if remote[key] != counts:
                    errors[fid] = "conflicting duplicate fighter-round"
                else:
                    duplicates.add(key)
                continue
            remote[key] = counts
        except ValueError as exc:
            errors[fid] = str(exc)
    for (fid, side), (name, end) in fighters.items():
        for n in range(1, end + 1):
            key = fid, side, n
            data = remote.get(key)
            issues = errors.get(fid, "")
            if issues:
                status = "invalid"
            elif data is None:
                status = "missing_remote"
            elif key not in local:
                status = "missing_local"
            else:
                issues = ",".join(k for k, a, b in zip(METRICS, data, local[key]) if a != b)
                status = "conflict" if issues else "matched"
                if not issues and key in duplicates:
                    issues = "identical duplicate collapsed"
            yield (*key, name, status, source, issues, *(data or [None] * len(METRICS)))


def check_results(db, results):
    """Compare previously imported fights as well as the new rows. Never silently replace a correction."""
    remote = defaultdict(set)
    for row in records(results, RESULTS):
        remote[link_id(row[-1])].add(tuple(row[:-1]))
    discrepancies = []
    checked = 0
    for fid, *data in db.execute("""SELECT f.fight_id,e.name,f.bout,a.result||'/'||b.result,
        division,method,cast(end_round AS text),end_time,time_format,referee,details
        FROM fights f JOIN events e USING(event_id)
        JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
        JOIN participants b ON b.fight_id=f.fight_id AND b.side=2"""):
        if fid not in remote:
            continue  # e.g. a new, direct-only event
        checked += 1
        if tuple(data) not in remote[fid]:
            discrepancies.append(fid)
    if discrepancies:
        raise ValueError(
            "Historical fight details changed. Review before import: " + ", ".join(discrepancies)
        )
    return checked


def refresh(history=ALL_DB, output=STORE):
    # Pin both files to the same upstream commit to avoid mixed event snapshots.
    revision = json.loads(fetch(REVISION))["sha"]
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Invalid revision")
    base = RAW + revision + "/ufc_fight_"
    source = base + "stats.csv"
    results, stats = fetch(base + "results.csv"), fetch(source)
    with closing(sqlite3.connect(history.as_uri() + "?mode=ro", uri=True, timeout=30)) as db:
        db.execute("BEGIN")
        checked = check_results(db, results)
        rows = list(audit(db, results, stats, source))
    counts = Counter(r[4] for r in rows)
    if not counts["matched"] or counts["missing_remote"] > len(rows) * 0.1:
        raise ValueError("Incomplete mirror response. Keeping previous snapshot.")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(sqlite3.connect(output, timeout=30)) as db, db:
        cols = ",".join(m + " INTEGER" for m in METRICS)
        db.executescript(f"""
            CREATE TABLE IF NOT EXISTS round_audit(
                fight_id TEXT,side INTEGER,round_no INTEGER,fighter TEXT,
                status TEXT,source TEXT,issues TEXT,{cols},
                PRIMARY KEY(fight_id,side,round_no));
            CREATE VIEW IF NOT EXISTS verified_rounds AS
                SELECT * FROM round_audit WHERE status='matched';
            CREATE TABLE IF NOT EXISTS sync_info(
                checked_utc TEXT,source TEXT,revision TEXT,summary TEXT);
        """)
        db.execute("DELETE FROM round_audit")
        db.executemany(
            "INSERT INTO round_audit VALUES (" + ",".join("?" * len(rows[0])) + ")", rows
        )
        db.execute(
            "INSERT INTO sync_info VALUES (?,?,?,?)", (now, source, revision, json.dumps(counts))
        )
    return dict(checked_utc=now, revision=revision, counts=dict(counts), result_rows=checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--watch", action="store_true", help="Refresh every seven days while running"
    )
    args = parser.parse_args()
    while True:
        try:
            print(json.dumps(refresh()), flush=True)
        except Exception as exc:
            if not args.watch:
                raise
            print("Round collection failed:", exc, flush=True)
        if not args.watch:
            break
        time.sleep(7 * 86400)
