"""Offline input checks. Use invented records so a scrape cannot silently move the goalposts."""

from unittest import TestCase
from pipeline.contract import canonical, seconds
from pipeline.sources.consensus import panel, vote
from pipeline.s3 import put
from unittest.mock import Mock
from io import BytesIO


class Dimensions(TestCase):
    """Division precedence matters when one label is a substring of another."""

    def test_title(self):
        self.assertEqual(canonical("UFC Lightweight Title Bout"), "Lightweight")

    def test_longest(self):
        self.assertEqual(canonical("Light Heavyweight"), "Light Heavyweight")

    def test_women(self):
        self.assertEqual(canonical("Women’s Flyweight Bout"), "Women's Flyweight")

    def test_case(self):
        self.assertEqual(canonical("heavyWEIGHT"), "Heavyweight")

    def test_no_partial(self):
        self.assertEqual(canonical("Superheavyweight"), "Other")

    def test_catch(self):
        self.assertEqual(canonical("Catch Weight"), "Other")

    def test_no_name(self):
        self.assertEqual(canonical(None), "Other")

    def test_short_final(self):
        self.assertEqual(seconds("3 Rnd (5-5-5)", 3, "0:07", 3), 7)

    def test_long_first(self):
        self.assertEqual(seconds("2 Rnd (10-5)", 2, "4:15", 1), 600)

    def test_third(self):
        self.assertEqual(seconds("5 Rnd (5-5-5-5-5)", 5, "0:04", 3), 300)

    def test_negative_clock(self):
        with self.assertRaises(ValueError):
            seconds("", 1, "-1:05", 1)

    def test_seconds_rollover(self):
        with self.assertRaises(ValueError):
            seconds("", 1, "4:60", 1)

    def test_missing_length(self):
        with self.assertRaises(ValueError):
            seconds("3 Rnd (5)", 3, "1:23", 2)

    def test_invalid_index(self):
        with self.assertRaises(ValueError):
            seconds("3 Rnd (5-5-5)", 3, "4:15", 0)

    def test_extra_round(self):
        with self.assertRaises(ValueError):
            seconds("3 Rnd (5-5-5)", 3, "4:15", 4)


class Panels(TestCase):
    """Reject partial or corrupt cards instead of silently inventing votes."""

    def setUp(self):
        self.rows = [(j, r, 10, 9) for j in ["Alice", "Bella", "Chris"] for r in (1, 2, 3)]

    def bad(self, row):
        with self.assertRaises(ValueError):
            panel([row] + self.rows[1:], 3)

    def test_total(self):
        self.assertEqual(panel(self.rows, 3)[1][0], ("Alice", 30, 27))

    def test_order(self):
        self.assertEqual(panel(reversed(self.rows), 3)[0], panel(self.rows, 3)[0])

    def test_missing(self):
        with self.assertRaises(ValueError):
            panel(self.rows[:-1], 3)

    def test_duplicate(self):
        self.bad(self.rows[1])

    def test_extra_judge(self):
        with self.assertRaises(ValueError):
            panel(self.rows + [("Fourth", i, 9, 10) for i in (1, 2, 3)], 3)

    def test_no_name(self):
        self.bad(("", 1, 10, 9))

    def test_alias(self):
        self.bad(("ALICE", 1, 10, 9))

    def test_negative(self):
        self.bad(("Alice", 1, -1, 9))

    def test_boolean(self):
        self.bad(("Alice", True, 10, 9))

    def test_beyond_end(self):
        self.bad(("Alice", 4, 10, 9))

    def test_over_ten(self):
        self.bad(("Alice", 1, 11, 9))

    def test_split(self):
        self.assertEqual(vote([("a", 30, 27), ("b", 28, 29), ("c", 28, 29)]), 2)

    def test_draw(self):
        self.assertEqual(vote([("a", 30, 27), ("b", 28, 29), ("c", 29, 29)]), 0)


class UploadContract(TestCase):
    """Exercise upload behavior with a fake client. Never configure or contact AWS."""

    def setUp(self):
        self.client = Mock()
        self.client.exceptions.ClientError = type("ClientError", (Exception,), {})

    def send(self, name="rows.gz", body=b"abc"):
        put(self.client, {"round-evidence": "rounds"}, [("round-evidence", name, body)])
        return self.client.put_object.call_args.kwargs

    def conflict(self, status=412, body=b"abc"):
        error = self.client.exceptions.ClientError()
        error.response = {"ResponseMetadata": {"HTTPStatusCode": status}}
        self.client.put_object.side_effect = error
        self.client.get_object.return_value = {"Body": BytesIO(body)}

    def test_destination(self):
        self.assertEqual(self.send()["Bucket"], "rounds")

    def test_json(self):
        self.assertEqual(self.send("manifest.json")["ContentType"], "application/json")

    def test_compression(self):
        self.assertEqual(self.send()["ContentType"], "application/gzip")

    def test_no_overwrite(self):
        self.assertEqual(self.send()["IfNoneMatch"], "*")

    def test_encryption(self):
        self.assertEqual(self.send()["ServerSideEncryption"], "AES256")

    def test_checksum(self):
        self.assertEqual(self.send()["ChecksumAlgorithm"], "SHA256")

    def test_bytes(self):
        self.assertEqual(self.send(body=b"xyz")["Body"], b"xyz")

    def test_idempotent(self):
        self.conflict()
        self.send()
        self.client.get_object.assert_called_once_with(Bucket="rounds", Key="rows.gz")

    def test_collision(self):
        self.conflict(body=b"different")
        with self.assertRaises(RuntimeError):
            self.send()

    def test_non_conflict_propagates(self):
        self.conflict(status=403)
        with self.assertRaises(self.client.exceptions.ClientError):
            self.send()
        self.client.get_object.assert_not_called()
