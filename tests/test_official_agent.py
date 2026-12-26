"""Offline UFC.com scraper regression tests using synthetic snippets."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import sqlite3

from pipeline.sources.official_agent import (
    key,
    edge_names,
    image_for,
    Page,
    observations,
    collect,
    NEWS,
    SEEDS,
)

BOUTS = [
    (
        "2025-12-06",
        "UFC 323: Dvalishvili vs. Yan 2",
        "second",
        5,
        "Merab Dvalishvili",
        "merab",
        "Petr Yan",
        "yan",
    ),
    (
        "2026-10-24",
        "UFC 333: Volkanovski vs. Evloev",
        "third",
        5,
        "Petr Yan",
        "yan",
        "Merab Dvalishvili",
        "merab",
    ),
]
ARTICLE = NEWS + list(SEEDS)[1]
IMAGE = "https://ufc.com/images/styles/inline/s3/2026-10/ufc-333-scorecard.png"
RESULT = "Petr Yan defeated Merab Dvalishvili by decision (48–47, 47-48, 48-47)"
HTML = (
    f'<link rel="canonical" href="{ARTICLE}"><h1>Official scorecards | UFC 333</h1>'
    f'<h3>Co-main event: {RESULT}</h3><img alt="{RESULT}" src="{IMAGE}">'
)


class ArticleIdentity(TestCase):
    """Image captions are clues, not scorecards. Never pick between ambiguous links."""

    def test_diacritics(self):
        self.assertEqual(key("Błachowicz"), "blachowicz")

    def test_punctuation(self):
        self.assertEqual(key("O’Malley"), "omalley")

    def test_no_prefix(self):
        self.assertNotIn("jan", edge_names("Jansen won", False))

    def test_left_boundary(self):
        self.assertIn("petryan", edge_names("UFC: Petr Yan", True))

    def test_right_boundary(self):
        self.assertIn("petryan", edge_names("Petr Yan by decision", False))

    def test_ambiguous_rematch(self):
        page = type("Page", (), {"images": [("Petr Yan Merab Dvalishvili", "", IMAGE)]})
        self.assertIsNone(image_for(page, BOUTS, "third"))

    def test_conflicting_images(self):
        rows = [("Petr Yan Merab Dvalishvili", "", url) for url in (IMAGE, IMAGE + "2")]
        self.assertIsNone(image_for(type("Page", (), {"images": rows}), BOUTS[1:], "third"))


class UfcArticles(TestCase):
    def parse(self, html=HTML, bouts=BOUTS):
        return observations(Page(html), ARTICLE, bouts)

    def test_rematch_and_repeated_caption(self):
        self.assertEqual(
            self.parse(),
            [
                dict(
                    fight_id="third",
                    winner_id="yan",
                    url=ARTICLE,
                    totals=[[48, 47]] * 3,
                    image_url=IMAGE,
                )
            ],
        )
        other = self.parse(
            "<h1>UFC 323</h1><p>Official result: Petr Yan (49-46, 49-46, 48-47)"
            " defeats Merab Dvalishvili by unanimous decision</p>"
        )
        self.assertEqual(other[0]["fight_id"], "second")
        self.assertEqual(other[0]["winner_id"], "yan")
        self.assertEqual(other[0]["totals"], [[49, 46], [49, 46], [48, 47]])

    def test_reject_ambiguous_or_invalid(self):
        for html in (
            HTML.replace("333", "300"),
            HTML.replace("48–47", "48"),
            HTML.replace("48–47", "51–47"),
            HTML.replace("Petr Yan", "Petr Yana"),
            HTML.replace("Merab Dvalishvili", "Merab Dvalishvilian"),
        ):
            self.assertFalse(self.parse(html))
        self.assertFalse(self.parse(HTML, BOUTS + [BOUTS[-1]]))
        self.assertNotIn(
            "image_url", self.parse(HTML.replace("https://ufc.com/", "https://example.org/"))[0]
        )

    def test_conflicting_claims_retained(self):
        conflict = (
            HTML + "<p>Merab Dvalishvili defeated Petr Yan by decision (48-47,48-47,48-47)</p>"
        )
        self.assertEqual({o["winner_id"] for o in self.parse(conflict)}, {"merab", "yan"})

    def test_non_numbered_card_requires_date_or_headline(self):
        day = '<meta property="article:published_time" content="2026-10-21">'
        body = f"<h1>UFC Fight Night</h1><p>{RESULT}</p>"
        bouts = [("2026-10-24", "UFC Fight Night: Volkanovski vs. Evloev", *BOUTS[1][2:])]
        self.assertFalse(self.parse(day + body, bouts))
        dated = day + '<meta name="description" content="October 24, 2026">' + body
        self.assertEqual(self.parse(dated, bouts)[0]["fight_id"], "third")

    def test_archive_links_restricted(self):
        p = Page(
            '<a href="/news/ufc-333-scorecards"></a><a href="https://example.org/news/ufc-323-scorecards"></a>'
        )
        self.assertEqual(p.links, ["ufc-333-scorecards"])

    def test_cache_readonly_and_rate_limit(self):
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            db = cache / "ufc.sqlite"
            con = sqlite3.connect(db)
            con.executescript("""
                CREATE TABLE events(event_id,date,name);
                CREATE TABLE fights(fight_id,event_id,end_round,method);
                CREATE TABLE participants(fight_id,side,fighter,fighter_id);
                INSERT INTO events VALUES (1,'2026-10-24','UFC 333');
                INSERT INTO fights VALUES ('third',1,5,'Decision - Unanimous');
                INSERT INTO participants VALUES ('third',1,'Petr Yan','yan'),
                                                ('third',2,'Merab Dvalishvili','merab');
            """)
            con.close()
            (cache / "333.html").write_text(HTML)
            with patch(
                "pipeline.sources.official_agent.subprocess.check_output",
                return_value=b"Limited\n429",
            ) as fetch:
                rows = collect(db, cache, offline=True)
                fetch.assert_not_called()
                self.assertEqual(rows, self.parse())
                self.assertEqual(rows, collect(db, cache))
                fetch.assert_called_once()
            self.assertEqual(json.loads((cache / "observations.json").read_text()), rows)
