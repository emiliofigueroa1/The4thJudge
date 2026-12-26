"""Parse the dbt project with local fixtures and anonymous usage reporting disabled."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

project = Path(__file__).resolve().parents[1]
dbt = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
if not dbt.is_file():
    raise SystemExit("Run with the Python executable from the dbt environment.")
with TemporaryDirectory(prefix=".parse-", dir=project) as folder:
    check = Path(folder)
    (check / "profiles.yml").write_bytes((project / "profiles.yml.example").read_bytes())
    env = {
        **os.environ,
        "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
        "DBT_LOG_PATH": str(check / "logs"),
        "DBT_TARGET_PATH": str(check / "target"),
        "DBT_PROFILES_DIR": str(check),
        "SF_ACCOUNT": "local",
        "SF_USER": "local",
        "SF_ROLE": "local",
        "SF_WAREHOUSE": "local",
        "SF_DATABASE": "local",
        "JUDGE_RELEASE_ID": "0" * 64,
        "DO_NOT_TRACK": "1",
    }
    # Use this environment's Python even when the project directory was moved.
    subprocess.run(
        [
            sys.executable,
            str(dbt),
            "--no-send-anonymous-usage-stats",
            "parse",
            "--no-partial-parse",
            "--profiles-dir",
            str(check),
            "--target-path",
            str(check / "target"),
        ],
        cwd=project,
        env=env,
        check=True,
    )
    doc = json.loads((check / "target" / "manifest.json").read_text(encoding="utf-8"))
    for kind in ("model", "test"):
        nodes = [name for name in doc["nodes"] if name.startswith(kind + ".fourthjudge.")]
        print(f"{kind} count: {len(nodes)}")
        if not nodes:
            raise SystemExit("Empty dbt graph")
