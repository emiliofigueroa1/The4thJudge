"""Protect the repository layout after moving the original prototype.

Keep this suite independent of Git, the local release and installed packages.
It should work when the tracked files are exported to a new directory.
"""

import json
from pathlib import Path
import re
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]


class Checkout(TestCase):
    def test_documentation_links(self):
        guides = [ROOT / "README.md", *ROOT.glob("*/README.md"), *ROOT.glob("docs/*.md")]
        for guide in guides:
            for link in re.findall(r"\]\(([^)]+)\)", guide.read_text()):
                if ":" in link or link.startswith("#"):
                    continue
                with self.subTest(guide=guide.name, link=link):
                    self.assertTrue((guide.parent / link.split("#")[0]).exists())

    def test_earlier_pages(self):
        for page in ("index.html", "elo.html", "rankings-template.html"):
            self.assertTrue((ROOT / "frontend/legacy" / page).samefile(ROOT / "legacy" / page))

    def test_shared_dependencies(self):
        self.assertTrue((ROOT / "legacy/requirements.txt").samefile(ROOT / "requirements.txt"))

    def test_legacy_sources(self):
        for file in (ROOT / "legacy").glob("0*/*"):
            if file.suffix in {".py", ".java", ".md", ".txt", ".html", ".sql"}:
                self.assertTrue(file.is_file(), str(file))

    def test_launchers(self):
        for name in ("Start Replay", "Developer Key", "Start Arcade", "Start GSP", "verify"):
            path = ROOT / (name + ".command")
            self.assertTrue(path.stat().st_mode & 0o100, name)

    def test_replay_port(self):
        start = json.loads((ROOT / "frontend/package.json").read_text())["scripts"]["start"]
        port = start.split("-p ")[1]
        launcher = (ROOT / "Start Replay.command").read_text()
        self.assertIn("http://127.0.0.1:" + port + "/", launcher)
        self.assertIn("-p " + port, launcher)

    def test_loopback(self):
        scripts = json.loads((ROOT / "frontend/package.json").read_text())["scripts"]
        for name in ("dev", "start"):
            self.assertIn("-H 127.0.0.1", scripts[name])

    def test_private_paths_ignored(self):
        ignores = (ROOT / ".gitignore").read_text().splitlines()
        for pattern in ("/runtime/", "*.key", "*.sqlite*", ".env*", "*.pem"):
            self.assertIn(pattern, ignores)

    def test_public_assets(self):
        for asset in (ROOT / "frontend/public").rglob("*"):
            self.assertFalse(asset.is_symlink(), str(asset))
            self.assertNotIn(asset.suffix, {".key", ".sqlite", ".pem", ".db", ".crt"})

    def test_openapi_is_read_only(self):
        spec = json.loads((ROOT / "docs/openapi.json").read_text())
        self.assertTrue(spec["paths"])
        for endpoint, operations in spec["paths"].items():
            self.assertEqual(set(operations), {"get"}, endpoint)
