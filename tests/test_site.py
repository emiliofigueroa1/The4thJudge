"""Production-build smoke tests for the one Next site. Only the fixture receives a lab key.

The preview runs on an ephemeral loopback port with its own empty review desk.
The serving database and archive snapshots are mounted read-only by the application.
"""

import os, shutil, socket, subprocess, tempfile, time
from pathlib import Path
from unittest import TestCase
import httpx
from pipeline.contract import ROOT, RUN


class Website(TestCase):
    @classmethod
    def setUpClass(cls):
        stage = tempfile.TemporaryDirectory(dir=RUN)
        cls.addClassCleanup(stage.cleanup)
        app = Path(stage.name) / "frontend"
        temp = app.parent / "runtime"
        app.mkdir()
        temp.mkdir()
        for name in (
            "app",
            "components",
            "public",
            "lib",
            "package.json",
            "package-lock.json",
            "next.config.mjs",
        ):
            source = ROOT / "frontend" / name
            (shutil.copytree if source.is_dir() else shutil.copyfile)(source, app / name)
        (app / "node_modules").symlink_to(ROOT / "frontend/node_modules", target_is_directory=True)
        for name in ("serving.sqlite", "builds", "feeds", "arcade"):
            (temp / name).symlink_to(RUN / name)
        (temp / "apex-state").mkdir()
        (temp / "apex-state/access.key").write_text(os.urandom(32).hex())
        node = os.environ.get("JUDGE_NODE") or "node"
        cli = [node, "node_modules/next/dist/bin/next"]
        subprocess.run([*cli, "build", "--webpack"], cwd=app, check=True, timeout=240)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        server = subprocess.Popen([*cli, "start", "-H", "127.0.0.1", "-p", str(port)], cwd=app)

        def stop():
            if server.poll() is None:
                server.terminate()
                server.wait(timeout=10)

        cls.addClassCleanup(stop)
        cls.web = httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10)
        cls.addClassCleanup(cls.web.close)
        for _ in range(80):
            if server.poll() is not None:
                raise RuntimeError("Preview stopped")
            try:
                if cls.web.get("/").status_code == 200:
                    break
            except httpx.ConnectError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Preview failed to start")
        # Test the allowed path with the same session issuer as the server action.
        script = """import {readFileSync} from 'node:fs';
        import {unlock} from './lib/developer.mjs';
        const host=process.argv[1];
        const h=new Headers({host,origin:'http://'+host,'sec-fetch-site':'same-origin'});
        process.stdout.write(unlock(h,readFileSync('../runtime/apex-state/access.key','utf8')));"""
        cookie = subprocess.check_output(
            [node, "--input-type=module", "-e", script, f"127.0.0.1:{port}"], cwd=app, text=True
        )
        cls.dev = {"Cookie": "judge_lab=" + cookie}
        cls.bout = "/api/archive?id=5c3c4bcc6c746ca0"

    def test_search(self):
        self.assertIn("Find fights", self.web.get("/").text)

    def test_search_api(self):
        self.assertGreater(self.web.get("/api/archive?kind=all").json()["total"], 0)

    def test_guest(self):
        data = self.web.get(self.bout + "&research=true").json()
        self.assertNotIn("analysis", data)
        self.assertTrue(all("earned" not in r for r in data["rounds"]))

    def test_key_screen(self):
        self.assertIn("Unlock the decision lab", self.web.get("/apex").text)

    def test_lab_denied(self):
        self.assertEqual(self.web.get("/api/apex").status_code, 401)

    def test_old_badge_denied(self):
        self.assertEqual(self.web.get("/api/apex?badge=1").status_code, 401)

    def test_host(self):
        self.assertEqual(
            self.web.get(self.bout, headers={"Host": "example.invalid"}).status_code, 403
        )

    def test_cross_site(self):
        self.assertEqual(
            self.web.get(
                "/api/apex", headers={**self.dev, "Sec-Fetch-Site": "cross-site"}
            ).status_code,
            403,
        )

    def test_get_only(self):
        self.assertEqual(self.web.post("/api/archive").status_code, 405)

    def test_research(self):
        self.assertIn("analysis", self.web.get(self.bout, headers=self.dev).json())

    def test_authorized_lab(self):
        self.assertEqual(len(self.web.get("/api/apex", headers=self.dev).json()["summary"]), 126)

    def test_private_cache(self):
        self.assertIn(
            "no-store", self.web.get(self.bout, headers=self.dev).headers["cache-control"]
        )

    def test_invalid_entry(self):
        self.assertEqual(self.web.get("/api/archive?id=missing").status_code, 404)
