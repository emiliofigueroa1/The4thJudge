# Archived first version

These notes describe the original prototype. For the current app, see the [main guide](../README.md). Run the commands below from this directory.

# The4thJudge

A local Java scorer and Python dashboard for comparing UFC fights that went to a decision. Each fighter independently earns up to 100 points. Choose Royce Gracie (28 factors), Randy Couture (34 factors) Matt Hughes (27 round-calibrated factors) or GSP (27 fight-calibrated factors per round). Career Elo spans every fight method. Each fight has a breakdown showing which statistics contributed to each score.

[Explore the 28 scoring scales and Elo formulas](SCORING.md)

[Modern scoring, judge panels and evaluation](MODERN.md)

## Current project

Start with the [GSP setup guide](../docs/GSP.md) for the historical replay pipeline and the [Next.js frontend](../frontend/). The [Java engine](../engine/) scores completed actions and control in historical rounds. The [pipeline](../pipeline/) prepares the local snapshot used by the [read-only API](../api/) and replay archive. The [warehouse project](../warehouse/) contains the Snowflake and dbt setup. Keep credentials, snapshots and generated data local.

The earlier scorer, calibration methods and dashboard below remain available. Their databases differ from the GSP serving snapshot.

## Frontend

The [Next.js replay arcade](../frontend/) contains the React screens, historical fight browser, animated replays, Elo boards and read-only archive route. See the [frontend guide](../frontend/README.md) for setup and data requirements. The [legacy HTML pages](../frontend/legacy/) remain linked to the existing dashboard so its paths keep working.

## Original dashboard quick start

Use macOS or Linux with Python 3.9+, curl and a JDK 17 or newer with both `java` and `javac` on PATH. The monitor uses Unix file locking.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 collector.py
python3 ranking_monitor.py --once
python3 dashboard.py
```

The first collection needs internet access. If the direct site asks for browser verification, check the archive result. Wait for decisions to import before starting the monitor. The dashboard prints a loopback address and opens your browser. Control-C stops the server.

The repository contains source code only. The database, generated rankings and weight history stay on your machine. To use the optional Finder launcher with a virtual environment, install the dependencies in `.venv` as above.

Search a fighter, event, or date. Select a round, choose a fighter, then save any corrections. Blank means unknown. Control is stored in seconds. The totals recalculate from round entries. The database records each changed field in edits. Strike breakdowns are independent fields, so adjust associated totals when making corrections.

## Local ingestion and optional S3

After each collection, the project exports compressed tables for all fights and for decisions under `ingestion-data/`. Run `python3 ingestion.py` to export the current databases without scraping. AWS uploads are disabled by default. See [Ingestion and S3 setup](INGESTION.md) for release history, tests and optional cloud deployment.

## Storage and coverage

Open ufc.sqlite in a SQLite editor or run `sqlite3 ufc.sqlite < examples.sql` in this folder. Back up the database with the collector stopped before bulk edits. The two views are fighter_totals and round_comparison. The source tables are events, fights, participants, profiles and rounds. Source order is stored as side 1 or 2. Do not infer corner color from it. Decisions, including available judge scores, appear as source text in fights.details.

The initial import uses [Greco1899's UFCStats archive](https://github.com/Greco1899/scrape_ufc_stats). The missing event metadata for [Road to UFC 4.6](https://www.ufc.com/event/road-ufc-season-4-semifinals) was filled from UFC. Historical profiles are matched by unique name, so links are provisional.

### Separate performance history and judging outcomes

* `all_fights.sqlite` is the local source archive for every method. The collector imports new fight IDs here once. It includes finishes, draws and no contests.
* `ufc.sqlite` is the editable decision archive. Each sync copies only unanimous, split and majority decisions, including judged draws. SQL triggers reject other methods. Repeating a sync preserves existing corrections.
* `ratings.sqlite` is the rebuildable Scale B.1 and Elo cache. Existing Scale B files are retained separately. Only decision winners train the percentages used to set factor weights.

The matchup predictor asks who would have the edge **if a match went to the judges**. Select two fighters in the same division. Performance estimates pool the actual seconds fought across all, the last five or the last three recorded bouts across all divisions without any division weighting, including losses and partial rounds. Missing metrics contribute neither counts nor time. A decision uses its editable copy once. The source copy stays intact. Historical head-to-head results and the four decision record factors use only decisions. The predictor gives no credit for missing decision records. A recognized division determines roster eligibility. Once selected, each fighter contributes all bouts linked by fighter ID, including catchweight and unclassified bouts. The archive and score endpoints never show individual finishes.

Run `python3 -m unittest test_split test_ratings` for offline tests using temporary databases.

## Updates

Run `python3 collector.py` for one check or add `--watch` for continuous collection without the dashboard. Avoid running two copies. Each check tries the public archive first, then [UFCStats](https://ufcstats.com/statistics/events/completed?page=all) for recent events. The direct site requested browser verification at setup, so the direct import path remains unverified. The archive may lag. Check the footer or sync_log for source errors. Reload the dashboard to see newly imported fights.

Refreshes append unseen fight IDs and preserve existing rows, including manual changes. Corrections to existing results, profile changes and missing historical rounds are not automatically merged. New direct records may have only a profile name and URL. The collector does not score bouts or modify Java files.

## Local agents and code

The launcher runs the dashboard, collection and ratings on this Mac. Leave it running. Nothing is scheduled at login. A project-local JDK under .runtime takes priority over PATH. Restart after modifying Java or Python.

1. **Collection** in `collector.py` checks for new fights every six hours. It imports all results into all_fights.sqlite and copies decisions into ufc.sqlite. Manual corrections on the decision side take precedence.
2. **Calibration and scoring** in `ranking_monitor.py` checks both databases for commits every ten seconds. It rebuilds the scales and calls `Scorer.java` on all fights, combining both sources once per ID. A file lock keeps concurrent dashboards from running duplicate rating jobs.
3. **Career replay** in `elo.py` runs as part of the same refresh. It replays the history in date order before publishing scores, ratings and rating history together in one transaction. Replaying instead of incrementing stored totals prevents duplicate awards and lets corrections propagate into later fights. A failed computation leaves the prior successful database snapshot in place.

Use `python3 ranking_monitor.py --once` with the monitor stopped to rebuild. Generated files include linear-weights.csv, linear-weights.html, elo-rankings.csv and ratings-status.json. In ratings.sqlite, current_weights and weight_history show model versions, performance stores both scores per fight, scores exposes only decisions, leaderboard stores each fighter's last ratings, and elo_history records each side's pre-fight rating, change and end-of-day rating. The older scoring.sqlite is no longer an input.

## Independent scoring

Scale B.1 retains the 28 Scale B weights. Compute higher-value win percentages from decisive decisions with unequal, available values. Round to two decimal places, subtract 45 percentage points, floor at zero, and normalize to 100 points using largest remainders. That sum is the maximum available to each fighter individually. The existing pre-fight heuristic is not added.

For a higher-is-better statistic, credit is weight × clamp((value − low) / (high − low), 0, 1). For an inverse factor, use the complement. Missing values earn zero. Age, reach and prior losses currently favor lower values by historical association. This is a modeling assumption and can change with the data. A zero count of strikes earns zero, and above-cap values earn only the cap.

The scale uses nearest-rank percentiles on fighter performances across all methods. Short bouts are still scored and included in Elo and matchup history. Bouts under five minutes do not set per-15-minute pace or accuracy thresholds, to limit the effect of short bursts.

* Counts and control time use actual elapsed seconds, rescaled to 900 seconds. The full-credit cutoff for significant strikes landed is the larger of 200 and the 99th percentile. Total strikes landed use the same rule with their own distribution. Other counts and accuracies use the 95th percentile, starting at zero.
* Age, height and reach span their 5th to 95th percentiles. Win rate spans zero to one. Prior decision counts use the 95th percentile. Zero attempts make accuracy unavailable.
* `Scorer.load(Path.of("linear-weights.csv")).score(first, second, elapsedSeconds)` scores raw Fighter counts. The two-argument overload assumes 900 seconds. For a pooled matchup, predictor.py supplies per-15-minute values directly to the same Java engine. The predictor shows each fighter's latest career Elo separately. Elo isn't an extra 29th factor.

## Career rankings

Open /elo from the dashboard. Every fighter starts at 1500. Standard Elo uses an expected result of 1 / (1 + 10^((opponent − self)/400)) and a change of 32 × (result − expected). Wins count as 1, draws as 0.5 and losses as 0. No contests produce no update. Both sides exchange the same number of points. Same-day tournament bouts all use the day's starting ratings before applying the summed changes.

Performance Elo is an experimental second ladder. Its K is 32 × (1 + clamp((winner score − loser score)/100, −0.25, 0.25)). A win still gains points if the loser outscores the winner. Draws, fights without round coverage and the initial period use K=32. Only features observed on both sides affect the Elo margin. Current dashboard scores use the latest scale. To prevent future results changing past ratings, Elo uses calibration through the previous calendar year, starting once that history has 200 decisions with winners. The four decision-record factors use only earlier dates. Official outcomes, opponent quality, short fights, correlated features and profile matching can all affect rankings. These scores are neither impartial ground truth nor probabilities.

The rankings include retired fighters and combine divisions. An asterisk indicates an unlinked provisional record. Missing IDs are grouped by name, with division separation for names matching existing profiles. This can split or combine real careers. Ratings cover the available archive only. The standard ladder is a result-only comparison for the experimental adjustment.
