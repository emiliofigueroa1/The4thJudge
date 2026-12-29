"""Run the media export on synthetic records without reaching a photo host."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json
from scripts.credit_index import check_index, export_credits


class Credits(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.photos = self.root / "portraits"
        self.photos.mkdir()
        self.id = "0" * 16
        self.out = self.root / "visitor/media.json"
        (self.root / "media.json").write_text(
            json.dumps(
                {
                    self.id: {
                        "photo_card": "ufc-300",
                        "photo": "sensitive.png",
                        "country": "Brazil",
                        "code": "BR",
                    }
                }
            )
        )
        (self.photos / (self.id + ".png")).write_bytes(b"private")

    def test_excludes_portraits_and_image_addresses(self):
        export_credits(self.root, self.out)
        self.assertEqual(list(self.out.parent.iterdir()), [self.out])
        self.assertEqual(
            json.loads(self.out.read_text())[self.id],
            {"country": "Brazil", "code": "BR", "source": "https://www.ufc.com/event/ufc-300"},
        )

    def test_matching_bio_only(self):
        for fid in [self.id, "a" * 16]:
            (self.photos / (self.id + ".json")).write_text(
                json.dumps({"source": "https://www.ufc.com/athlete/demo", "fighter_id": fid})
            )
            export_credits(self.root, self.out)
            self.assertEqual("athlete/demo" in self.out.read_text(), fid == self.id)

    def test_reject_inserted_media(self):
        export_credits(self.root, self.out)
        for bad in [
            {"photo": "secret.png"},
            {"source": "https://www.ufc.com.evil.test/athlete/demo"},
        ]:
            self.out.write_text(json.dumps({self.id: bad}))
            with self.assertRaises(ValueError):
                check_index(self.out)
