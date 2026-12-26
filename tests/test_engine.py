"""Compile the scorer and run its deterministic fixtures in a disposable directory."""

import tempfile, subprocess, unittest
from pipeline.build import java_bin
from pipeline.contract import ROOT


class JavaSuites(unittest.TestCase):
    def test_java(self):
        with tempfile.TemporaryDirectory() as path:
            subprocess.run(
                [
                    java_bin("javac"),
                    "-encoding",
                    "UTF-8",
                    "-Xlint:all",
                    "-d",
                    path,
                    *map(str, (ROOT / "engine").glob("*.java")),
                    *map(str, (ROOT / "tests/java").glob("*.java")),
                ],
                check=True,
            )
            for suite in ("EngineTest", "EngineContracts", "ReleaseContracts"):
                subprocess.run([java_bin("java"), "-cp", path, suite, path], check=True)
