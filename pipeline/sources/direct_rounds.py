"""Compare selected public UFC Record Book leaders against raw UFCStats counts.
Individual and combined records can overlap and share provenance. Never treat
them as independent votes. Null side means combined, null round means whole bout.
"""

from collections import defaultdict
from contextlib import closing
from datetime import datetime
from pathlib import Path
import json
import re
import sqlite3
import subprocess
import time
import unicodedata

BASE = "https://statleaders.ufc.com/"
PAGES = ("round", "round-comb", "fight", "fight-comb")
METRICS = {
    "Sig Strikes Landed": "significant_landed",
    "Sig Strikes Attempted": "significant_attempted",
    "Total Strikes Landed": "total_landed",
    "Total Strikes Attempted": "total_attempted",
    "Takedowns Landed": "takedowns_landed",
    "Takedowns Attempted": "takedowns_attempted",
    "Submission Attempts": "submission_attempts",
    "Knockdowns Landed": "knockdowns",
    "Distance Strikes Landed": "distance_landed",
    "Sig Clinch Strikes Landed": "clinch_landed",
    "Sig Ground Strikes Landed": "ground_landed",
    "Sig Head Strikes Landed": "head_landed",
    "Sig Body Strikes Landed": "body_landed",
}


def key(name):
    folded = unicodedata.normalize("NFKD", name.casefold()).encode("ascii", "ignore").decode()
    return re.sub("[^a-z0-9]", "", folded)


def records(html, page):
    from bs4 import BeautifulSoup

    for group in BeautifulSoup(html, "html.parser").select("article.results-group"):
        heading = group.select_one("h3")
        metric = METRICS.get(heading.get_text(strip=True)) if heading else None
        if not metric:
            continue
        for row in group.select(".results-table--tr"):
            cells = row.find_all("span", recursive=False)
            if len(cells) != (5 if page.startswith("round") else 4):
                continue
            people = [key(a.get_text(" ", strip=True)) for a in cells[1].find_all("a")]
            if len(people) != 2 or not all(people) or people[0] == people[1]:
                continue
            date, _, event = cells[-1].get_text(strip=True).partition("|")
            try:
                day = datetime.strptime(date.strip(), "%m-%d-%Y").date().isoformat()
            except ValueError:
                continue
            # Top row puts "Round 4" after the total, subsequent rows put "R4" first.
            data = [c.get_text(strip=True) for c in cells[2:-1]]
            values = [int(x) for x in data if re.fullmatch("[0-9]+", x)]
            rnd = [int(m[1]) for x in data if (m := re.fullmatch(r"R(?:ound )?([1-9][0-9]*)", x))]
            if len(values) != 1 or len(rnd) != int(page.startswith("round")):
                continue
            yield day, key(event), *people, rnd[0] if rnd else None, metric, values[0]


def index(db):
    matches = defaultdict(list)
    for (
        fid,
        day,
        event,
        a,
        b,
        end,
    ) in db.execute("""SELECT f.fight_id,e.date,e.name,a.fighter,b.fighter,f.end_round
        FROM fights f JOIN events e USING(event_id)
        JOIN participants a ON a.fight_id=f.fight_id AND a.side=1
        JOIN participants b ON b.fight_id=f.fight_id AND b.side=2"""):
        matches[day, key(event), key(a), key(b)].append((fid, 1, end))
        matches[day, key(event), key(b), key(a)].append((fid, 2, end))
    return matches


def compare(db, matches, page, rows):
    groups = defaultdict(list)
    for day, event, a, b, rnd, metric, official in dict.fromkeys(rows):
        possible = matches.get((day, event, a, b), [])
        if len(possible) != 1:
            continue
        fid, side, end = possible[0]
        if rnd is not None and (type(rnd) is not int or not 1 <= rnd <= end):
            continue
        if type(official) is not int or official < 0:
            continue
        if page.endswith("-comb"):
            side = None
        if metric not in METRICS.values():
            raise ValueError("Unknown metric")
        found = db.execute(
            f"""SELECT side,round_no,{metric} FROM rounds WHERE fight_id=?
                 AND (? IS NULL OR side=?) AND (? IS NULL OR round_no=?)""",
            (fid, side, side, rnd, rnd),
        ).fetchall()
        expected = {
            (s, r)
            for s in ([side] if side else [1, 2])
            for r in ([rnd] if rnd else range(1, end + 1))
        }
        local = None
        if (
            len(found) == len(expected)
            and {(s, r) for s, r, v in found} == expected
            and all(v is not None for s, r, v in found)
        ):
            local = sum(v for s, r, v in found)
        groups[fid].append(
            dict(side=side, round_no=rnd, metric=metric, official=official, local=local)
        )
    for fid, observations in groups.items():
        checked = [x for x in observations if x["local"] is not None]
        diff = [x for x in checked if x["local"] != x["official"]]
        status = (
            "conflict"
            if diff
            else "matched"
            if len(checked) == len(observations)
            else "unavailable"
        )
        yield dict(
            fight_id=fid,
            url=BASE + page,
            status=status,
            compared=len(checked),
            disagreements=diff,
            observations=observations,
        )


def save(file, data):
    tmp = file.with_suffix(file.suffix + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(file)


def collect(history: Path, cache: Path, *, refresh=False):
    """Read cached pages unless explicitly asked for fresh public pages."""
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    outcomes, audit = [], {}
    with closing(sqlite3.connect(history.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        matches = index(db)
        for i, page in enumerate(PAGES):
            file = cache / (page + ".html")
            try:
                if refresh:
                    if i:
                        time.sleep(1)
                    html = subprocess.check_output(
                        ["curl", "--proto", "=https", "-fsSL", "--max-time", "25", BASE + page],
                        encoding="utf-8",
                    )
                else:
                    html = file.read_text(encoding="utf-8")
                rows = list(records(html, page))
                if not rows:
                    raise ValueError("No record rows")
                observed = list(compare(db, matches, page, rows))
                if refresh:
                    save(file, html)
                outcomes.extend(observed)
                audit[page] = dict(
                    rows=len(rows),
                    linked=sum(len(r["observations"]) for r in observed),
                    compared=sum(r["compared"] for r in observed),
                    conflicts=sum(len(r["disagreements"]) for r in observed),
                )
            except (ValueError, OSError, subprocess.CalledProcessError) as exc:
                audit[page] = dict(unavailable=str(exc))
    save(cache / "report.json", json.dumps(audit, indent=2))
    save(cache / "observations.json", json.dumps(outcomes, indent=2))
    return outcomes


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("history", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--fetch-approved", action="store_true")
    args = parser.parse_args()
    data = collect(args.history, args.cache, refresh=args.fetch_approved)
    print(len({x["fight_id"] for x in data}), "bouts", sum(x["compared"] for x in data), "values")
    if not data:
        raise SystemExit("No links. See report.json")
