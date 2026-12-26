"""Collect source evidence before SQL staging. The offline mode only parses local files."""

import os, sys, time, json
from pathlib import Path
from contextlib import closing
import collector as c, round_agent, scorecard_agent, official_agent, direct_rounds, mma_agent


def additional(root, *, offline):
    cache, decisions = root.parent, root / "ufc.sqlite"
    data = dict(
        ufc=official_agent.collect(decisions, cache / "ufc_official", offline=offline),
        mma=mma_agent.collect(decisions, cache / "mma_checks", offline=offline),
        records=direct_rounds.collect(
            root / "all_fights.sqlite", cache / "round_checks", refresh=not offline
        ),
    )
    prior = root / "checks.json"
    if prior.exists():
        previous = json.loads(prior.read_text())
        for name, rows in data.items():
            if previous.get(name) and not rows:
                raise ValueError("Missing " + name + " evidence. Keeping previous release.")
    official_agent.atomic(prior, json.dumps(data, sort_keys=True).encode())
    print("Extra evidence:", {k: len(v) for k, v in data.items()}, flush=True)


def update(root):
    root.mkdir(exist_ok=True, parents=True)
    path = root / "all_fights.sqlite"
    dec = root / "ufc.sqlite"

    def timed(label, task):
        start = time.monotonic()
        result = task()
        print(f"{label} took {time.monotonic() - start:.2f}s", flush=True)
        return result

    with closing(c.connect(path)) as full, closing(c.connect(dec)) as decisions:
        c.schema(full, decisions_only=False)
        c.schema(decisions)
        timed("Mirror", lambda: c.archive(full))
        try:
            timed("Completed events", lambda: c.direct(full))
        except Exception as err:
            print(
                "Direct check unavailable. Using validated mirror.", type(err).__name__, flush=True
            )
        c.project_decisions(decisions, path)
    print(
        timed("Round checks", lambda: round_agent.refresh(path, root / "round_stats.sqlite")),
        flush=True,
    )
    timed(
        "Judge panels",
        lambda: scorecard_agent.sync(decisions=dec, store=root / "scorecards.sqlite"),
    )
    timed("Source checks", lambda: additional(root, offline=False))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("--fetch-approved", "--offline"):
        raise SystemExit("Run via pipeline.weekly with explicit source approval.")
    os.umask(0o077)
    root = Path(sys.argv[2]).resolve()
    if sys.argv[1] == "--offline":
        additional(root, offline=True)
    else:
        update(root)
