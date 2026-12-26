"""Read public UFC scorecard articles. No judge attribution or round inference.

Each article yields an independent winner ID and an unordered multiset of three
[high, low] final totals per unambiguous fight. Fighter names and event identity
are matched before comparing scores. Neither local outcomes nor local totals
participate in identification. Photos and duplicate text count once per source.
"""

import argparse
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import time
import unicodedata
from contextlib import closing
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

HOST = "https://www.ufc.com"
INDEX = HOST + "/scorecards"
NEWS = HOST + "/news/"
SEEDS = {
    "official-judges-scorecards-ufc-323-dvalishvili-vs-yan-2": "323",
    "ufc-333-volkanovski-vs-evloev-official-scorecards": "333",
}
SLUG = re.compile(r"[a-z0-9_-]{1,170}")
EVENT = re.compile(r"\bufc\s+(\d{3})\b", re.I)
PAIR = re.compile(r"(?<!\d)(\d\d)\s*[-–—−]\s*(\d\d)(?!\d)")
WIN = re.compile(r"\b(?:defeats?|defeated|def\.?|beats?|beat)\s+", re.I)


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.links, self.lines, self.headlines = [], [], []
        self.images, self.heading = [], ""
        self.description = self.published = self.canonical = ""
        self.tag = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4", "p", "title", "li"):
            self.tag, self.parts = tag, []
        elif tag == "a" and a.get("href"):
            url = urljoin(HOST, a["href"]).split("?")[0].split("#")[0]
            if url.startswith(NEWS):
                slug = url[len(NEWS) :]
                if SLUG.fullmatch(slug) and "scorecard" in slug and "ufc" in slug:
                    self.links.append(slug)
        elif tag == "meta":
            if a.get("name") == "description":
                self.description = a.get("content") or ""
            if a.get("property") == "article:published_time":
                self.published = (a.get("content") or "")[:10]
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href") or ""
        elif tag == "img":
            alt, src = a.get("alt") or "", a.get("src") or ""
            if alt:
                self.lines.append(alt)
            if re.fullmatch(
                r"https://(?:www\.)?ufc\.com/images/styles/inline/s3/[^\s]+\.(?:jpe?g|png|webp)(?:\?[^\s]*)?",
                src,
                re.I,
            ):
                self.images.append((alt, self.heading, src))

    def handle_data(self, data):
        if self.tag:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == self.tag:
            line = " ".join(" ".join(self.parts).split())
            if tag.startswith("h"):
                self.heading = line
            (self.headlines if tag in ("title", "h1") else self.lines).append(line)
            self.tag = None


def key(name):
    name = unicodedata.normalize("NFKD", name.casefold().replace("ł", "l").replace("ø", "o"))
    return re.sub("[^a-z0-9]", "", name)


def image_for(page, candidates, fid):
    """Return a link for review, never treat a caption as an image transcription."""
    links = set()
    for alt, heading, url in page.images:
        label = alt or (heading if "scorecard" in url.lower() else "")
        label = key(label)
        matched = [r[2] for r in candidates if key(r[4]) in label and key(r[6]) in label]
        if matched == [fid]:
            links.add(url)
    return next(iter(links)) if len(links) == 1 else None


def edge_names(fragment, left):
    # Match complete names at the boundary next to "defeats". Do not accept
    # "Jan" as a prefix of "Jansen", even when the other fighter matches.
    words = PAIR.sub(" ", fragment).replace(":", " ").split()
    return {
        key(" ".join(words[-n:] if left else words[:n])) for n in range(1, min(9, len(words)) + 1)
    }


def roster(decisions):
    with closing(sqlite3.connect(decisions.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("""SELECT e.date, e.name, f.fight_id, f.end_round,
                   a.fighter, a.fighter_id, b.fighter, b.fighter_id
            FROM fights f JOIN events e USING(event_id)
            JOIN participants a ON f.fight_id=a.fight_id AND a.side=1
            JOIN participants b ON f.fight_id=b.fight_id AND b.side=2
            WHERE a.fighter_id <> b.fighter_id AND a.fighter_id<>'' AND b.fighter_id<>''
                  AND f.method LIKE 'Decision%'""").fetchall()


def event_rows(page, bouts):
    title = " ".join(page.headlines)
    numbers = set(EVENT.findall(title))
    if len(numbers) == 1:
        n = numbers.pop()
        return [r for r in bouts if EVENT.findall(r[1]) == [n]]
    if numbers or "ufc" not in title.lower():
        return []
    # Non-numbered events need a unique event identity close to publication.
    try:
        published = date.fromisoformat(page.published)
    except ValueError:
        return []
    matches = []
    for row in bouts:
        day, event = row[:2]
        d = date.fromisoformat(day)
        if EVENT.search(event) or abs((d - published).days) > 10:
            continue
        month = d.strftime("%B")
        dated = re.search(
            r"\b(?:" + month + "|" + month[:3] + r"\.?)\s+0?" + str(d.day) + r"\b",
            page.description,
            re.I,
        )
        headline = key(event.split(":")[-1])
        if dated or (len(headline) >= 8 and headline in key(title)):
            matches.append(row)
    return matches if len({r[:2] for r in matches}) == 1 else []


def observations(page, url, bouts):
    candidates = event_rows(page, bouts)
    found = {}
    for line in page.lines:
        scores = sorted(
            (sorted((int(x), int(y)), reverse=True) for x, y in PAIR.findall(line)), reverse=True
        )
        sides = WIN.split(line)
        if len(scores) != 3 or len(sides) != 2 or "decision" not in line.lower():
            continue
        left, right = edge_names(sides[0], True), edge_names(sides[1], False)
        matches = []
        for _, _, fid, rounds, a, aid, b, bid in candidates:
            if any(not 0 < lo <= hi <= 10 * rounds for hi, lo in scores):
                continue
            for winner, wid, loser in ((a, aid, b), (b, bid, a)):
                if key(winner) and key(loser) and key(winner) in left and key(loser) in right:
                    matches.append((fid, wid))
        if len(matches) == 1:
            fid, winner = matches[0]
            # Keep divergent claims visible to consensus rather than choosing the first.
            record = dict(fight_id=fid, winner_id=winner, totals=scores, url=url)
            found[json.dumps(record, sort_keys=True)] = record
    for record in found.values():
        image = image_for(page, candidates, record["fight_id"])
        if image:
            record["image_url"] = image
    return list(found.values())


def atomic(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(payload)
    os.replace(tmp.name, path)


def collect(decisions, cache, *, pages=60, max_fetch=36, offline=False):
    """Bounded incremental backfill, using cache when a page is unavailable."""
    cache = Path(cache)
    cache.mkdir(exist_ok=True, parents=True, mode=0o700)
    bouts = roster(Path(decisions))
    calls, last, failures, blocked = 0, 0, [], False

    def request(url, path, ttl):
        nonlocal calls, last, blocked
        cached = path.is_file()
        if (
            not offline
            and not blocked
            and calls < max_fetch
            and (not cached or time.time() - path.stat().st_mtime > ttl)
        ):
            time.sleep(max(0, 1.25 - (time.monotonic() - last)))
            last = time.monotonic()
            calls += 1
            try:
                raw = subprocess.check_output(
                    [
                        "curl",
                        "-q",
                        "-sS",
                        "--proto",
                        "=https",
                        "--max-time",
                        "15",
                        "--max-filesize",
                        "3000000",
                        "-w",
                        "\n%{http_code}",
                        url,
                    ],
                    timeout=20,
                )
                raw, code = raw.rsplit(b"\n", 1)
                blocked = code in (b"403", b"429") or b"Checking your browser" in raw
                if code != b"200" or blocked:
                    raise ValueError("Unavailable UFC page")
                page = Page(raw.decode("utf8"))
                if (
                    url.startswith(NEWS)
                    and (not page.headlines or page.canonical != url)
                    or url.startswith(INDEX)
                    and not page.links
                ):
                    raise ValueError("Unexpected or unavailable UFC page")
                atomic(path, raw)
                return page
            except (OSError, subprocess.SubprocessError, ValueError) as err:
                failures.append([url, type(err).__name__])
                blocked = blocked or len(failures) >= 5
        if cached:
            return Page(path.read_text(encoding="utf8"))
        return None

    seen, records = set(), []

    def article(slug):
        if slug in seen:
            return
        seen.add(slug)
        url = NEWS + slug
        path = cache / (SEEDS.get(slug, slug) + ".html")
        page = request(url, path, 30 * 86400)
        if page and page.canonical == url:
            records.extend(observations(page, url, bouts))

    for slug in SEEDS:
        article(slug)
    for n in range(pages):
        path = cache / (f"archive-{n}.html" if n else "archive.html")
        page = request(INDEX + (f"?page={n}" if n else ""), path, 86400 if n == 0 else 7 * 86400)
        if page and not page.links and n and not (cache / f"archive-{n + 1}.html").exists():
            break
        if not page and not path.exists() and n and not (cache / f"archive-{n + 1}.html").exists():
            break
        if page:
            for slug in page.links:
                article(slug)
    # Preserve previous articles when the index changes or pagination is unavailable.
    for path in sorted(cache.glob("*.html")):
        slug = path.stem
        if slug not in seen and SLUG.fullmatch(slug) and "scorecard" in slug and "ufc" in slug:
            page = Page(path.read_text(encoding="utf8"))
            if page.canonical == NEWS + slug:
                records.extend(observations(page, NEWS + slug, bouts))
    records.sort(key=lambda r: (r["fight_id"], r["url"]))
    if records:
        atomic(cache / "observations.json", json.dumps(records, indent=2).encode())
    atomic(
        cache / "report.json",
        json.dumps(
            dict(
                requests=calls,
                errors=failures,
                observations=len(records),
                articles=len({r["url"] for r in records}),
            ),
            indent=2,
        ).encode(),
    )
    return records


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2] / "runtime"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("decisions", nargs="?", type=Path, default=root / "feeds/ufc.sqlite")
    parser.add_argument("cache", nargs="?", type=Path, default=root / "ufc_official")
    parser.add_argument("--pages", type=int, default=60)
    parser.add_argument("--max-fetch", type=int, default=36)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--offline", action="store_true")
    mode.add_argument("--fetch-approved", action="store_true")
    args = parser.parse_args()
    collect(
        args.decisions, args.cache, pages=args.pages, max_fetch=args.max_fetch, offline=args.offline
    )
    print((args.cache / "report.json").read_text())
