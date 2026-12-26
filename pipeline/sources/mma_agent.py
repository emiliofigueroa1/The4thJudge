"""Direct MMA Decisions scorecards, a transcription check for the MMA Decisions feed.

Calls use the existing collector's BeautifulSoup environment. No odds, fan scores,
media votes or projections. The scraper never reads local outcomes to orient data.
"""

from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import time
import unicodedata
from urllib.parse import quote

BASE = "https://mmadecisions.com/"
# Source locators for regression checks, not outcomes. Match each fetched page
# against the decision archive using its actual event, date and both names.
PRIORITY = (
    "decision/16431/Petr-Yan-vs-Merab-Dvalishvili",
    "decision/15839/Petr-Yan-vs-Merab-Dvalishvili",
    "decision/13847/Merab-Dvalishvili-vs-Petr-Yan",
    # Missing panels identified from the event index during the first audit.
    "decision/16063/Davey-Grant-vs-Adrian-Luna-Martinetti",
    "decision/16055/Victor-Valenzuela-vs-Max-Griffin",
    "decision/16101/Alexander-Volkov-vs-Waldo-Cortes-Acosta",
    "decision/16221/Nurullo-Aliev-vs-Mike-Davis",
    "decision/16436/Zach-Reese-vs-Mickey-Gall",
    "decision/16504/Matthieu-Letho-Duclos-vs-Modestino-Rodrigues",
)
SOURCE_PATH = re.compile(r"(event|decision)/(\d+)/([\w.+%'-]+)")


def key(value):
    folded = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in folded if c.isalnum())


def text(node):
    return " ".join(node.get_text(" ", strip=True).split())


def parse(html):
    from bs4 import BeautifulSoup

    return BeautifulSoup(html, "html.parser")


def event_key(event):
    # Some Fight Nights have different ESPN+ numbering. Match the actual
    # headliner and date, and require the exact numbered card where present.
    head, sep, title = event.partition(":")
    if not sep or not head.startswith("UFC "):
        raise ValueError("unknown event")
    return (head if re.fullmatch(r"UFC \d+", head) else "UFC", key(title))


def index(decisions):
    by_event = {}
    with closing(sqlite3.connect(decisions.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        for fid, day, name, n, a, b in db.execute("""
          SELECT f.fight_id, e.date, e.name, f.end_round, a.fighter, b.fighter
          FROM fights f JOIN events e USING(event_id)
          JOIN participants a ON f.fight_id=a.fight_id AND a.side=1
          JOIN participants b ON f.fight_id=b.fight_id AND b.side=2
          WHERE f.method LIKE 'Decision - %'"""):
            try:
                event = event_key(name)
            except ValueError:
                continue
            names = (key(a), key(b))
            if all(names) and names[0] != names[1]:
                match = (day, event, frozenset(names))
                by_event.setdefault(match, []).append((fid, n, names))
    return by_event


def extract(doc, url, by_event):
    event = doc.select_one('a[href^="event/"]')
    fighters = [key(text(node)) for node in doc.select('a[href^="fighter/"]')]
    if not event or len(set(fighters)) != 2 or len(fighters) != 2:
        raise ValueError("expected an event and two fighters")
    location = event.find_parent("td")
    date = location and re.search(r"\b[A-Z][a-z]+ \d{1,2}, \d{4}\b", text(location))
    if not date:
        raise ValueError("missing date")
    day = datetime.strptime(date[0], "%B %d, %Y").date().isoformat()
    matches = by_event.get((day, event_key(text(event)), frozenset(fighters)), [])
    if len(matches) != 1:
        raise ValueError("missing or ambiguous date, event and fighter match")
    fid, n, names = matches[0]
    rounds = []
    judges = set()
    for anchor in doc.select('a[href^="judge/"]'):
        judge = text(anchor)
        table = anchor.find_parent("table")
        if not table or not key(judge) or key(judge) in judges:
            raise ValueError("missing or duplicate judge")
        judges.add(key(judge))
        rows = [
            [text(cell) for cell in row.find_all("td", recursive=False)]
            for row in table.find_all("tr")
        ]
        if (
            len(rows) != n + 3
            or any(len(row) != 3 for row in rows[1:])
            or [row[0] for row in rows[1:]] != ["ROUND", *map(str, range(1, n + 1)), "TOTAL"]
        ):
            raise ValueError("malformed judge table or wrong number of rounds")
        # Identify the score columns independently of fighter order on the
        # page. Namesakes and ambiguous abbreviated headers do not qualify.
        labels = [key(label) for label in rows[1][1:]]
        orders = [
            (x, y)
            for x, y in ((1, 2), (2, 1))
            if names[0].endswith(labels[x - 1]) and names[1].endswith(labels[y - 1])
        ]
        if not all(labels) or len(orders) != 1:
            raise ValueError("ambiguous judge score headers")
        a, b = orders[0]
        pairs = [(int(row[a]), int(row[b])) for row in rows[2:]]
        if any(v < 1 or v > 10 for pair in pairs[:-1] for v in pair):
            raise ValueError("invalid score")
        if tuple(map(sum, zip(*pairs[:-1]))) != pairs[-1]:
            raise ValueError("incorrect judge total")
        rounds.extend([judge, r, x, y] for r, (x, y) in enumerate(pairs[:-1], 1))
    if len(judges) != 3:
        raise ValueError("incomplete panel")
    return dict(fight_id=fid, url=url, rounds=rounds)


def save(path, data):
    tmp = path.with_suffix(path.suffix + ".partial")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def collect(decisions: Path, cache: Path, *, offline=False, limit=30):
    """Check the trilogy, recent UFC cards and previously cached direct sheets."""
    cache.mkdir(parents=True, exist_ok=True)
    by_event = index(decisions)
    failures, accepted = {}, {}
    budget = max(0, min(limit, 30)) + 6
    errors = 0

    def load(path):
        nonlocal budget, errors
        if path == "decisions-by-event/":
            file = cache / "events.html"
        elif part := SOURCE_PATH.fullmatch(path):
            file = cache / ((part[2] if part[1] == "decision" else "event-" + part[2]) + ".html")
        else:
            raise ValueError("unexpected MMA Decisions path")
        if file.exists() and (offline or time.time() - file.stat().st_mtime < 86400):
            return parse(file.read_text(encoding="utf-8"))
        if offline or budget <= 0 or errors >= 3:
            failures[path] = "no fresh cache, offline or request limit"
            return None
        budget -= 1
        time.sleep(1.25)
        try:
            data = subprocess.check_output(
                [
                    "curl",
                    "-fsS",
                    "--proto",
                    "=https",
                    "--max-time",
                    "12",
                    "--max-filesize",
                    "1500000",
                    BASE + quote(path, safe="/+%"),
                ]
            )
            html = data.decode("utf-8")
            doc = parse(html)
            if not doc.title or "MMA Decisions" not in text(doc.title):
                raise ValueError("invalid page")
        except (ValueError, subprocess.CalledProcessError) as exc:
            failures[path] = str(exc)
            errors += 1
            return None
        save(file, html)
        return doc

    # A separate index keeps older sheets discoverable when the newest cards
    # move off the event list. Reparse each one against the current SQL snapshot.
    url_index = cache / "urls.json"
    remembered = json.loads(url_index.read_text()) if url_index.exists() else []
    remembered = {
        path
        for path in remembered
        if isinstance(path, str) and path.startswith("decision/") and SOURCE_PATH.fullmatch(path)
    }
    visited = set()

    def inspect(path, *, cached_only=False):
        if path in visited:
            return
        visited.add(path)
        doc = None if cached_only else load(path)
        if not doc:
            saved = cache / (path.split("/")[1] + ".html")
            if not saved.exists():
                return
            doc = parse(saved.read_text(encoding="utf-8"))
        try:
            item = extract(doc, BASE + quote(path, safe="/+%"), by_event)
        except ValueError as exc:
            failures[path] = str(exc)
            return
        remembered.add(path)
        fid = item["fight_id"]
        if fid in accepted and accepted[fid] != item:
            accepted[fid] = None
            failures[path] = "ambiguous source mapping"
        else:
            accepted[fid] = item

    for path in PRIORITY:
        inspect(path)
    cap = max(len(PRIORITY), min(limit, 30))
    events = load("decisions-by-event/") if len(visited) < cap else None
    if events:
        for link in events.select('a[href^="event/"]'):
            path = link["href"].strip()
            if len(visited) >= cap or errors >= 3 or budget <= 0:
                break
            if not text(link).startswith("UFC ") or not SOURCE_PATH.fullmatch(path):
                continue
            card = load(path)
            if not card:
                continue
            for bout in card.select('a[href^="decision/"]'):
                if len(visited) >= cap:
                    break
                href = bout["href"].strip()
                if SOURCE_PATH.fullmatch(href):
                    inspect(href)

    for path in sorted(remembered - visited):
        inspect(path, cached_only=True)
    save(url_index, json.dumps(sorted(remembered), indent=2))
    result = [v for v in accepted.values() if v is not None]
    save(cache / "failures.json", json.dumps(failures, indent=2))
    if result:
        save(cache / "observations.json", json.dumps(result, indent=2))
    print(f"MMA Decisions direct: {len(result)} matched panels; {len(failures)} checks unavailable")
    return result
