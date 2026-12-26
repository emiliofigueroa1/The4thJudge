"""One private summary and review queue per published build."""

from collections import Counter
from contextlib import closing
import json
import sqlite3


def write_report(folder):
    with closing(
        sqlite3.connect((folder / "serving.sqlite").resolve().as_uri() + "?mode=ro", uri=True)
    ) as db:
        status = Counter()
        review = []
        originals = []
        for (
            event,
            day,
            a,
            b,
            fid,
            report,
        ) in db.execute("""SELECT f.event, f.date, a.name, b.name, f.fight_id, c.report
            FROM card_checks c JOIN fights f USING(fight_id)
            JOIN participants p ON f.fight_id=p.fight_id AND p.side=1
            JOIN participants q ON f.fight_id=q.fight_id AND q.side=2
            JOIN fighters a ON a.fighter_id=p.fighter_id JOIN fighters b ON b.fighter_id=q.fighter_id
            ORDER BY f.date DESC, f.fight_id"""):
            card = json.loads(report)
            state = card["status"]
            status[state] += 1
            match = f"{day} · {event} · {a} vs. {b}"
            if state == "review":
                notes = ", ".join(card["issues"])
                action = "Unattributed totals only" if card["totals"] else "Panel withheld"
                review.append(f"| {match} | {notes} | {action} | `{fid}` |")
            if state == "sheet_reviewed":
                notes = ", ".join(card["issues"]) or "Consistent"
                originals.append(f"| [{match}]({card['links']['sheet']}) | {notes} |")
        complete = db.execute("SELECT count(distinct fight_id) FROM judge_rounds").fetchone()[0]
        if complete != sum(status[key] for key in ("compared", "single_source", "sheet_reviewed")):
            raise ValueError("Published panel count inconsistent")
        if sum(status.values()) != db.execute("SELECT count(*) FROM verdicts").fetchone()[0]:
            raise ValueError("Incomplete source report")
        text = [
            "# Decision evidence review",
            "",
            f"{sum(status.values()):,} decisions. {complete:,} complete panels, {status['totals_only']:,} with final totals only, "
            f"{status['review']:,} under review and {status['unavailable']:,} without usable cards.",
            "",
            "An original UFC scorecard takes priority over article text. The checks compare records. They never adjust a model score.",
            "",
            "## Inspected UFC scorecards",
            "",
            "| Original | Differences in secondary evidence |",
            "|---|---|",
            *originals,
            "",
            "## Open checks",
            "",
            "When all totals agree but attribution is disputed, only unnamed totals are shown. Source records remain in the private feeds.",
            "",
            "| Event and fight | Discrepancy | Display | UFCStats fight ID |",
            "|---|---|---|---|",
            *review,
        ]
        (folder / "review.md").write_text("\n".join(text) + "\n")
        return dict(status)
