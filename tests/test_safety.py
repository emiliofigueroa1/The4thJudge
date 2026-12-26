"""Exercise the actual build path with isolated data and intentional failures."""

from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import tempfile, contextlib, io, os
from pipeline import build, credentials, seal
from pipeline.contract import SOURCE, RUN
from pipeline.s3 import current, verify
from cryptography.exceptions import InvalidTag


class Safety(TestCase):
    def test_failure_preserves_database(self):
        with tempfile.TemporaryDirectory(dir=RUN) as t, contextlib.redirect_stdout(io.StringIO()):
            tmp = Path(t)
            with patch.object(build, "RUN", tmp), patch.object(credentials, "RUN", tmp):
                ref = current() / "input.tsv"
                first = build.build(SOURCE, ref)
                active = tmp / "serving.sqlite"
                old_stats = (tmp / "stats").resolve(strict=True)
                original = active.read_bytes()
                self.assertTrue(original.startswith(b"SQLite format 3"))
                bad = tmp / "wrong.tsv"
                bad.write_bytes(ref.read_bytes()[:20])
                with self.assertRaisesRegex(ValueError, "Warehouse input differs"):
                    build.build(SOURCE, bad)
                self.assertEqual(original, active.read_bytes())
                with patch.object(build, "engine", side_effect=RuntimeError("stopped")):
                    with self.assertRaisesRegex(RuntimeError, "stopped"):
                        build.build(SOURCE)
                self.assertEqual(original, active.read_bytes())
                self.assertEqual((tmp / "stats").resolve(strict=True), old_stats)
                self.assertTrue((old_stats / "landed.sqlite").is_file())
                replay = build.build(SOURCE)
                self.assertEqual(first["build_id"], replay["build_id"])
                self.assertEqual(first["counts"], replay["counts"])
                f = tmp / "builds" / first["build_id"]
                verify(f)
                next((f / "objects").rglob("*.gz")).write_bytes(b"unreadable")
                with self.assertRaisesRegex(ValueError, "Corrupted"):
                    verify(f)
                self.assertEqual(active.read_bytes(), original)

    def test_authentication_of_backup(self):
        with tempfile.TemporaryDirectory(dir=RUN) as t:
            file = Path(t) / "proof.t4j"
            key = os.urandom(32)
            with patch.object(
                seal, "members", return_value=[(RUN / "report.json", "release/serving.sqlite")]
            ):
                seal.seal(file, key)
            self.assertTrue(seal.read(file, key))
            with self.assertRaises(InvalidTag):
                seal.read(file, os.urandom(32))
            b = bytearray(file.read_bytes())
            b[-1] ^= 1
            file.write_bytes(b)
            with self.assertRaises(InvalidTag):
                seal.read(file, key)
