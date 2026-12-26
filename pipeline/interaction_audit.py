"""Retrospective coverage and a time-split test of extra information in each event."""

import argparse
import sqlite3
from contextlib import closing
from statistics import mean
from collections import defaultdict
from .contract import RUN


def report(db, cutoff="2022-01-01"):
    def count(query):
        return db.execute(query).fetchone()[0]

    decisions = count("SELECT count(*) FROM verdicts")
    sensitive = count("""SELECT count(DISTINCT fight_id) FROM round_leverage
                       WHERE fight_change=1 AND factor!='control_seconds'""")
    total = count("SELECT count(*) FROM round_response")
    covered = count("SELECT count(*) FROM round_response WHERE n>=3")
    bouts = count("SELECT count(DISTINCT fight_id) FROM round_response WHERE n>=3")

    def share(part, total):
        return f"{part / total:.1%}" if total else "no observations"

    out = [
        "# How much can the round archive explain?",
        "",
        f"Of {decisions:,} model decisions, {sensitive:,} ({share(sensitive, decisions)}) change winner or draw status if one recorded unit of a single non-time scoring category is removed in one round. This tests the scoring rule only.",
        "",
        f"{covered:,} of {total:,} event observations ({share(covered, total)}) have three or more historical comparisons, spanning {bouts:,} fights. Events can overlap in the same round.",
        "",
        f"## Chronological check at {cutoff}",
        "",
        "For each event, learn the average difference from the matched baseline using only earlier dates. Freeze it and measure whether adding it reduces mean absolute error in later, already completed rounds. Personal histories advance strictly by date. Both errors use the same holdout observations and units of significant strikes. Positive improvement means lower error.",
        "",
        "| Opponent recorded | Earlier n | Offset | Later n | Matched MAE | With offset | Improvement |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    groups = defaultdict(lambda: ([], []))
    for event, day, residual in db.execute("""SELECT exposure, date,following-starting-mean_change
          FROM round_response JOIN fights USING (fight_id) WHERE n>=3
          ORDER BY date,fight_id,round_no,side,exposure"""):
        groups[event][day >= cutoff].append(residual)
    for event, (early, late) in sorted(groups.items()):
        if not early or not late:
            out.append(f"| {event} | {len(early)} | — | {len(late)} | — | — | — |")
            continue
        offset = mean(early)
        base = mean(map(abs, late))
        extra = mean(abs(x - offset) for x in late)
        out.append(
            f"| {event} | {len(early)} | {offset:+.2f} | {len(late)} | {base:.2f} | {extra:.2f} | {base - extra:+.2f} |"
        )
    out.extend(
        [
            "",
            "This is a descriptive check for repeatability. Small changes can reflect noise. The same fighters appear repeatedly, exposures overlap, and requiring two complete rounds excludes early finishes. No individual cause or estimate of damage follows from this check.",
        ]
    )
    return "\n".join(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cutoff", default="2022-01-01")
    args = p.parse_args()
    from datetime import date

    with closing(sqlite3.connect((RUN / "serving.sqlite").as_uri() + "?mode=ro", uri=True)) as db:
        print(report(db, date.fromisoformat(args.cutoff).isoformat()))
