"""MMA Decisions contract tests. Run under the original feed environment."""

from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest
from unittest.mock import patch

from pipeline.sources import mma_agent as mma


class EventLabels(unittest.TestCase):
    """Preserve the numbered card when headliners repeat. Do not depend on ESPN numbering."""

    def test_number(self):
        self.assertEqual(mma.event_key("UFC 301: A vs B"), ("UFC 301", "avsb"))

    def test_tv(self):
        self.assertEqual(mma.event_key("UFC Fight Night: A vs B")[0], "UFC")

    def test_different_cards(self):
        self.assertNotEqual(mma.event_key("UFC 1: A vs B"), mma.event_key("UFC 2: A vs B"))

    def test_no_title(self):
        with self.assertRaises(ValueError):
            mma.event_key("UFC 300")

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            mma.event_key("Card: A vs B")

    def test_punctuation(self):
        self.assertEqual(mma.key("José O’Malley"), "joseomalley")


def panel():
    result = """<title>MMA Decisions</title>
      <a href="fighter/1/test">First Fighter</a>
      <a href="fighter/2/test">Second Opponent</a>
      <table><tr><td><a href="event/1/test">UFC 321: ABC vs. XYZ</a>
      January 01, 2025<br>Here</td></tr></table>"""
    for i in range(3):
        result += f"""<table><tr><td><a href="judge/{i}/test">Judge {i}</a></td></tr>
          <tr><td>ROUND</td><td>Opponent</td><td>Fighter</td></tr>
          <tr><td>1</td><td>9</td><td>10</td></tr>
          <tr><td>2</td><td>10</td><td>8</td></tr>
          <tr><td>TOTAL</td><td>19</td><td>18</td></tr></table>"""
    # Additional unrelated score rows from non-judges must be ignored.
    return result + "<table><tr><td>TOTAL</td><td>20</td><td>18</td></tr></table>"


@unittest.skipUnless(find_spec("bs4"), "run with the collector's BeautifulSoup environment")
class Cards(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name)
        self.source = self.cache / "ufc.sqlite"
        db = sqlite3.connect(self.source)
        db.executescript("""
        CREATE TABLE fights (fight_id, event_id, end_round, method);
        CREATE TABLE events (event_id, name, date);
        CREATE TABLE participants (fight_id, side, fighter);
        INSERT INTO fights VALUES ('x','a',2,'Decision - Split');
        INSERT INTO events VALUES ('a','UFC 321: ABC vs. XYZ','2025-01-01');
        INSERT INTO participants VALUES ('x',1,'First Fighter'),('x',2,'Second Opponent');
        """)
        db.close()
        self.index = mma.index(self.source)

    def test_oriented_by_table_labels(self):
        result = mma.extract(mma.parse(panel()), "source", self.index)
        self.assertEqual(result["rounds"][:2], [["Judge 0", 1, 10, 9], ["Judge 0", 2, 8, 10]])
        self.assertEqual(len(result["rounds"]), 6)

    def test_bad_cards(self):
        for before, after in (
            ("2025", "2024"),
            ("UFC 321", "UFC 999"),
            ("First Fighter", "Another Fighter"),
            (">19<", ">17<"),
            ("Judge 1", "Judge 0"),
            (">Opponent<", ">Fighter<"),
            (">2<", ">1<"),
            ("judge/0/test", "viewer/0/test"),
        ):
            with self.subTest(before=before), self.assertRaises(ValueError):
                mma.extract(mma.parse(panel().replace(before, after, 1)), "source", self.index)

    def test_cached_no_network(self):
        (self.cache / "16431.html").write_text(panel())
        with patch.object(
            mma.subprocess, "check_output", side_effect=AssertionError("network used")
        ):
            rows = mma.collect(self.source, self.cache, offline=True, limit=3)
        self.assertEqual([r["fight_id"] for r in rows], ["x"])
        self.assertTrue((self.cache / "observations.json").is_file())

    def test_replay_older_urls(self):
        (self.cache / "urls.json").write_text('["decision/900/Older-Card"]')
        (self.cache / "900.html").write_text(panel())
        with patch.object(
            mma.subprocess, "check_output", side_effect=AssertionError("network used")
        ):
            rows = mma.collect(self.source, self.cache, offline=True)
        self.assertEqual(rows[0]["url"], "https://mmadecisions.com/decision/900/Older-Card")

    def test_index_discovery(self):
        index = '<title>MMA Decisions</title><a href="event/77/UFC-321">UFC 321</a>'
        event = '<title>MMA Decisions</title><a href="decision/99/Test\r\n">A vs B</a>'
        with (
            patch.object(mma, "PRIORITY", ()),
            patch.object(mma.time, "sleep"),
            patch.object(
                mma.subprocess,
                "check_output",
                side_effect=[s.encode() for s in (index, event, panel())],
            ),
        ):
            rows = mma.collect(self.source, self.cache)
        self.assertEqual(rows[0]["url"], "https://mmadecisions.com/decision/99/Test")
