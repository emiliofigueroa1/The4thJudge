"""Reconcile observations before importing any judge records into the private release.

One upstream = one source family. Outcome text confirms the winner and the multiset
of totals only. Only complete, named panels can supply judge rounds. An inspected
UFC sheet is the primary record, subject to a bout and outcome identity check.
"""

from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata
from .direct_rounds import METRICS

SHEETS = Path(__file__).with_name("reviewed_cards.json")


def annotated(label):
    text = label.casefold()
    return "deducted:" in text or "technical decision" in text


def name(s):
    folded = unicodedata.normalize("NFKD", s.casefold())
    s = "".join(c for c in folded if c.isalpha())
    return {
        "michaelbell": "mikebell",
        "davebruce": "davidbruce",
        "davetirelli": "davidtirelli",
        "henryguery": "henrygueary",
        "christopherlee": "chrislee",
    }.get(s, s)


def vote(totals):
    a = sum(x > y for _, x, y in totals)
    b = sum(y > x for _, x, y in totals)
    return 1 if a >= 2 else 2 if b >= 2 else 0


def multiset(totals):
    return sorted((max(x, y), min(x, y)) for _, x, y in totals)


def panel(rows, n):
    grouped = defaultdict(dict)
    labels = {}
    for judge, rnd, x, y in rows:
        key = name(judge)
        if (
            not key
            or labels.setdefault(key, judge) != judge
            or rnd in grouped[key]
            or type(rnd) is not int
            or not 1 <= rnd <= n
            or any(type(v) is not int or not 1 <= v <= 10 for v in (x, y))
        ):
            raise ValueError("invalid or duplicate judge round")
        grouped[key][rnd] = (x, y)
    if len(grouped) != 3 or any(len(r) != n for r in grouped.values()):
        raise ValueError("incomplete panel")
    totals = [(labels[k], *map(sum, zip(*v.values()))) for k, v in grouped.items()]
    return grouped, totals


def details(raw, n, winner):
    """Keep a single orientation for the entire panel, including dissenting judges.
    UFCStats often prints the winning side second. A draw cannot disambiguate sides.
    """
    parts = re.findall(r"([^0-9]*?)(\d+)\s*-\s*(\d+)", raw or "")
    if len(parts) != 3:
        return [], False
    rows = []
    for label, x, y in parts:
        label = label.strip(" .")
        if not 0 < min(int(x), int(y)) <= max(int(x), int(y)) <= n * 10:
            return [], False
        if len(label) > 46 or len(label.split()) > 6 or annotated(label):
            label = ""
        rows.append((label, int(x), int(y)))
    if winner and vote(rows) and vote(rows) != winner:
        rows = [(j, y, x) for j, x, y in rows]
    return rows, bool(winner and vote(rows) == winner)


def compare_named(cards, raw, oriented):
    if not raw:
        return []
    if multiset(cards) != multiset(raw):
        return ["UFCStats totals differ"]
    first = {name(j): (x, y) for j, x, y in cards}
    second = {name(j): (x, y) for j, x, y in raw if name(j)}
    problems = []
    if not second.keys() <= first.keys():
        problems.append("judge names differ")
    if any(
        (first[j] != second[j] if oriented else sorted(first[j]) != sorted(second[j]))
        for j in first.keys() & second.keys()
    ):
        problems.append("named judge scores differ")
    return problems


def resolve(bout, imported, direct, articles, sheet=None, rejected=None):
    fid, day, event, n, a, b, result, raw = bout
    winner = {"W": 1, "L": 2, "D": 0}[result]
    winning_id = [None, a, b][winner]
    totals, oriented = details(raw, n, winner)
    sources, issues, panels, links = set(), [], [], {}
    if totals:
        sources.add("UFCStats")
    if rejected in ("card totals mismatch", "vote mismatch"):
        issues.append("Fight Canon " + rejected)
    if totals and ((winner and not oriented) or (not winner and vote(totals))):
        issues.append("UFCStats votes differ from outcome")

    def add(label, origin, rows):
        try:
            grouped, sums = panel(rows, n)
        except ValueError as err:
            issues.append(label + " " + str(err))
            return
        sources.add(origin)
        if vote(sums) != winner:
            issues.append(label + " vote differs from outcome")
            return
        panels.append((label, grouped, sums, rows))

    if sheet:
        if (sheet["date"], sheet["event_id"], sheet["ids"]) != (day, event, [a, b]):
            raise ValueError("Reviewed sheet identity changed for " + fid)
        links["sheet"] = sheet["url"]
        add(
            "ufc.com",
            "UFC.com",
            [
                (judge, r, *pair)
                for judge, scores in sheet["judges"].items()
                for r, pair in enumerate(scores, 1)
            ],
        )
        if not panels:
            raise ValueError("Reviewed scorecard requires rechecking for " + fid)
    for item in direct:
        links["mma"] = item["url"]
        add("mmadecisions", "MMA Decisions", item["rounds"])
    if imported:
        upstream = {row[-1] for row in imported}
        if len(upstream) != 1:
            raise ValueError("Mixed panel source " + fid)
        label = upstream.pop()
        add(
            label,
            "MMA Decisions" if label == "mmadecisions" else "UFC.com",
            [row[:-1] for row in imported],
        )
    chosen = []
    if panels:
        label, primary, sums, rows = panels[0]
        if any(data != primary for _, data, _, _ in panels[1:]):
            issues.append("rounds or judges differ between panels")
        issues.extend(compare_named(sums, totals, oriented))
        chosen = [(*row, label) for row in rows]
    else:
        sums = totals
    for article in articles:
        links["article"] = article["url"]
        sources.add("UFC.com")
        if article["winner_id"] != winning_id:
            issues.append("UFC.com caption winner differs")
        if sums and sorted(map(tuple, article["totals"])) != multiset(sums):
            issues.append("UFC.com caption totals differ")

    # Only an original inspected sheet resolves contradictions automatically.
    # A lone reliable totals record may be shown, but never expanded into rounds.
    fallback = []
    if sheet:
        status = "sheet_reviewed"
    elif issues:
        status = "review"
        chosen = []
        if (
            panels
            and oriented
            and set(issues) <= {"judge names differ", "named judge scores differ"}
            and sorted((x, y) for _, x, y in totals) == sorted((x, y) for _, x, y in sums)
        ):
            fallback = [
                dict(judge="Card " + str(i), first_total=x, second_total=y)
                for i, (x, y) in enumerate(sorted((x, y) for _, x, y in sums), 1)
            ]
    elif panels:
        status = "compared" if len(sources) > 1 else "single_source"
    elif oriented:
        status = "totals_only"
        fallback = [
            dict(judge=j or "Judge name unavailable", first_total=x, second_total=y)
            for j, x, y in totals
        ]
    else:
        status = "unavailable"
    return chosen, dict(
        status=status,
        sources=sorted(sources),
        issues=sorted(set(issues)),
        links=links,
        totals=fallback,
    )


def reconcile(db, source):
    """db is the read-only four-input transaction created by prepare()."""
    path = source / "checks.json"
    extra = json.loads(path.read_text()) if path.exists() else {}
    direct, articles, cards = defaultdict(list), defaultdict(list), defaultdict(list)
    sheets = json.loads(SHEETS.read_text())
    for item in extra.get("mma", []):
        direct[item["fight_id"]].append(item)
    for item in extra.get("ufc", []):
        articles[item["fight_id"]].append(item)
    # Resolve against the actual SQL input, including any local decision edits.
    # Never count combined and individual leaderboards as two independent votes.
    for record in extra.get("records", []):
        fid = record["fight_id"]
        table = (
            "ed"
            if db.execute("SELECT 1 FROM ed.fights WHERE fight_id=?", (fid,)).fetchone()
            else "base"
        )
        for item in record["observations"]:
            metric = item["metric"]
            if metric not in METRICS.values():
                raise ValueError("Unknown Record Book measurement")
            side, rnd = item["side"], item["round_no"]
            value = db.execute(
                f"""SELECT CASE WHEN count({metric})=count(*) THEN sum({metric}) END
                FROM {table}.rounds WHERE fight_id=? AND (? IS NULL OR side=?) AND (? IS NULL OR round_no=?)""",
                (fid, side, side, rnd, rnd),
            ).fetchone()[0]
            if value is not None and value != item["official"]:
                raise ValueError(
                    f"UFC Record Book discrepancy for {fid} {metric}. Review before publishing."
                )
    # Older data sometimes joins a deduction note directly to the judge's name.
    # Only strip it where a known, unambiguous full name ends that field.
    labels = [
        j
        for (j,) in db.execute("SELECT DISTINCT judge FROM cards.judge_rounds")
        if not annotated(j) and len(j.split()) >= 2
    ]
    for fid, *row in db.execute(
        "SELECT fight_id,judge,round_no,first,second,source FROM cards.judge_rounds ORDER BY 1,2,3"
    ):
        if annotated(row[0]):
            matches = [j for j in labels if row[0].endswith(" " + j)]
            if len(matches) == 1:
                row[0] = matches[0]
        cards[fid].append(row)
    rejected = {}
    if db.execute("SELECT 1 FROM cards.sqlite_master WHERE name='rejected'").fetchone():
        rejected = dict(db.execute("SELECT fight_id,reason FROM cards.rejected"))
    rounds, reports = [], []
    for bout in db.execute("""SELECT f.fight_id,e.date,e.event_id,f.end_round,a.fighter_id,b.fighter_id,a.result,f.details
        FROM ed.fights f JOIN ed.events e USING(event_id)
        JOIN ed.participants a ON f.fight_id=a.fight_id AND a.side=1
        JOIN ed.participants b ON f.fight_id=b.fight_id AND b.side=2 ORDER BY 1"""):
        fid = bout[0]
        rows, info = resolve(
            bout, cards[fid], direct[fid], articles[fid], sheets.get(fid), rejected.get(fid)
        )
        rounds.extend((fid, *r) for r in rows)
        reports.append((fid, json.dumps(info, sort_keys=True, ensure_ascii=False)))
    return rounds, reports
