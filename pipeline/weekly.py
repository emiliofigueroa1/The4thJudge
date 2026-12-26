"""Explicit opt-in to existing public data feeds. No API-side mutation or automatic upload."""

from contextlib import closing
from pathlib import Path
import argparse, fcntl, os, sqlite3, subprocess, time, sys, traceback
from .contract import ROOT, RUN, SOURCE
from .prepare import FILES
from .build import build


def seed(target, old):
    target.mkdir(mode=0o700, exist_ok=True)
    for filename in FILES.values():
        f = old / filename
        if not f.is_file() or (target / filename).exists():
            continue
        tmp = target / (filename + ".partial")
        with (
            closing(sqlite3.connect(f.resolve().as_uri() + "?mode=ro", uri=True)) as original,
            closing(sqlite3.connect(tmp)) as copy,
        ):
            original.backup(copy)
        os.replace(tmp, target / filename)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fetch-approved",
        action="store_true",
        help="Enable the existing UFCStats, mirror and Fight Canon fetches",
    )
    parser.add_argument(
        "--watch", action="store_true", help="Run first now and then every seven days while active"
    )
    parser.add_argument("--source", type=Path, default=SOURCE)
    args = parser.parse_args()
    if not args.fetch_approved:
        parser.error("No network activity. Explicit source approval required.")
    os.umask(0o077)
    RUN.mkdir(exist_ok=True, mode=0o700)
    target = RUN / "feeds"
    old_venv = args.source / ".venv" / "bin" / "python3"
    python = os.environ.get(
        "JUDGE_FEED_PYTHON", str(old_venv) if old_venv.is_file() else sys.executable
    )
    with (RUN / "weekly.lock").open("a") as fp:
        fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        seed(target, args.source)
        while True:
            started = time.monotonic()
            try:
                subprocess.run(
                    [
                        python,
                        "-B",
                        str(ROOT / "pipeline/sources/refresh.py"),
                        "--fetch-approved",
                        str(target),
                    ],
                    check=True,
                    timeout=3600,
                )
                build(target)
                print("Weekly local refresh complete", flush=True)
            except Exception:
                if not args.watch:
                    raise
                traceback.print_exc()
            if not args.watch:
                return
            time.sleep(max(0, 7 * 86400 - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
