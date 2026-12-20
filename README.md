# The4thJudge

A local Java scorer and Python dashboard for comparing UFC fights that went to a decision. The two fighters share 100 points across 28 statistics. Each fight has a breakdown showing which statistics contributed to each score.

## Quick start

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

## Storage and coverage

Open ufc.sqlite in a SQLite editor or run `sqlite3 ufc.sqlite < examples.sql` in this folder. Back up the database with the collector stopped before bulk edits. The two views are fighter_totals and round_comparison. The source tables are events, fights, participants, profiles and rounds. Source order is stored as side 1 or 2. Do not infer corner color from it. Decisions, including available judge scores, appear as source text in fights.details.

The initial import uses [Greco1899's UFCStats archive](https://github.com/Greco1899/scrape_ufc_stats). The missing event metadata for [Road to UFC 4.6](https://www.ufc.com/event/road-ufc-season-4-semifinals) was filled from UFC. Historical profiles are matched by unique name, so links are provisional. Only unanimous, split and majority decisions are stored, including judged draws. Filter participants.result to W or L for winner analysis. Event and profile directories are retained for matching. Dashboard counts include only events with decisions. The direct collector skips non-decision fight pages. The archive distributes mixed CSV files, which are filtered locally. SQLite rejects other fight methods on insert or update. Records calculated from this database now cover decisions only.

## Updates

Run `python3 collector.py` for one check or add `--watch` for continuous collection without the dashboard. Avoid running two copies. Each check tries [UFCStats](https://ufcstats.com/statistics/events/completed?page=all) and then the public archive. The direct site requested browser verification at setup, so the direct import path remains unverified. The archive may lag. Check the footer or sync_log for source errors. Reload the dashboard to see newly imported fights.

Refreshes append unseen fight IDs and preserve existing rows, including manual changes. Corrections to existing results, profile changes and missing historical rounds are not automatically merged. New direct records may have only a profile name and URL. The collector does not score bouts or modify Java files.

## Scale B scoring

Start UFCStats.command runs the collector and the ranking monitor with the dashboard. Keep the launcher running. Scores are for the whole fight even when a round is selected. The points breakdown follows the two displayed names. The 28 weights link opens the latest rankings. Reload an already open rankings tab after changes.

Agent 1 checks the sources every six hours. Agent 2 checks committed SQLite changes every ten seconds, including dashboard edits. Its input is the same local ufc.sqlite. A launch also forces a refresh. If present, a project-local JDK in `.runtime` takes precedence over PATH. Restart after changing the Java sources.

Scorer.java uses the higher-value win percentage rounded to two decimals. Subtract 45, clamp negative amounts to zero, then divide 100 points in proportion to those amounts. Rounding by largest remainder gives exactly 100.00 available points. Below 50% the lower value earns the points. A tie or unavailable comparison shares the points equally, so individual scores can have three decimals. There is no adjustment for margin or correlated statistics. No pre-fight composite is added. Prior records cover earlier decisions only. Judged draws are scored but excluded from win percentages.

Use Scorer.load(Path.of("decision-rankings.csv")).score(first, second) from Java with two Fighter instances. Reload the CSV for fresh weights. The database batch path also handles unknown profile fields. In scoring.sqlite, scores is keyed by fight_id, current_weights contains the 28 factors, and weight_history keeps changed versions. Allocation characters in position order are 1, 2, = or ? for first fighter, second fighter, tie or missing. The JSON status file records the last update and monitor heartbeat. To refresh once with the dashboard stopped, run python3 ranking_monitor.py --once in this directory.

These scores use completed fight statistics and the current archive including the scored fights. They measure statistical advantages and are not calibrated win probabilities or an independent accuracy test.
