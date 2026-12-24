# The4thJudge GSP

Local historical scoring. A complete Java 17 replay uses all eligible fight methods for careers and Elo. Only decisions receive round verdicts. The service is GET-only. Keep local data, credentials, generated weights and backups out of Git.

## Start here

Open **Start Replay.command** for the [Next.js replay arcade](http://127.0.0.1:3000/). It reads the existing snapshot for historical decisions, KO/TKO finishes, submissions and yearly Elo. See the [replay guide](frontend/README.md) for the local workflow, data coverage and source files.

### Older interface

Open **Start Arcade.command** in Finder to launch [The Fourth Judge](http://127.0.0.1:8445/) on this Mac. The splash screen opens an imaginary matchup. The other links open [historical decisions](http://127.0.0.1:8445/#history), [yearly Elo rankings](http://127.0.0.1:8445/#elo) or the [classic dashboard](http://127.0.0.1:8445/classic). The arcade uses only the local database for records, scores and standings. It can display optional images from UFC.com. See [arcade documentation](docs/ARCADE.md).

For both the dashboard and the authenticated script API, open **Start GSP.command** and visit [the local dashboard](http://127.0.0.1:8442/). Anyone on this Mac can read the dashboard while it runs. The launcher also starts the HTTPS API for scripts. Press Control-C in its Terminal window to stop both. To start just the dashboard from this repository, run

```sh
.venv/bin/python -m api.server --dashboard-only
```

To start only the HTTPS service, run

```sh
.venv/bin/python -m api.server
```

Use a second terminal to request a few decisions through a client that verifies the server certificate.

```sh
.venv/bin/python -m api.query '/api/v1/fights?limit=3'
.venv/bin/python -m api.query '/api/v1/fights/5c3c4bcc6c746ca0/statistical-scorecard'
.venv/bin/python -m api.query '/api/v1/rankings?division=Welterweight&limit=10'
```

The HTTPS service also serves the dashboard at `https://127.0.0.1:8443/`. The certificate is self-signed, valid for 365 days from generation. Use the pinned clients for scripts. Keep runtime/token and runtime/tls.key confidential. The dashboard uses neither credential in the browser. See [API reference and PowerShell examples](api/README.md).

## Reproduce the local build

On this machine use the prebuilt environments. On a fresh installation use Python 3.12 and a JDK 17 installation. Set JAVA_HOME to the JDK directory if the original project's embedded runtime is absent. Use separate environments.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
python3 -m venv .venv-dbt
.venv-dbt/bin/python -m pip install -r warehouse/requirements-dbt.txt
```

The following commands use no external services. The build reads the private `runtime/feeds` copies once checks.json exists, otherwise it reads the original Desktop/4thJudge. Read-only source files are all_fights.sqlite, ufc.sqlite, round_stats.sqlite and scorecards.sqlite. Override with `--source DIRECTORY`. The working copies produced in runtime/builds are immutable releases. Correct the sources before rebuilding.

```sh
.venv/bin/python -m pipeline.build
.venv/bin/python -m pipeline.evaluate
.venv/bin/python -m pipeline.s3
./verify.command
```

The verification suite uses a separate local HTTPS port, 18443. The verification suite starts and stops its own loopback server. It tests the Java engine, local SQL, read-only API and S3 packaging. dbt parses offline with dummy credentials. The SQL used offline comes directly from warehouse/models/eligible_fights.sql and fct_java_input.sql with simple local ref substitution.

## Local statistics

Each successful build refreshes two self-contained SQLite files together. Both cover decisions and finishes for both sides, including records excluded from scoring. The stable directory link `runtime/stats` points to the active build’s data directory.

| Open locally | Measurements | Best use |
|---|---|---|
| [rounds.sqlite](runtime/stats/rounds.sqlite) | All 22 recorded values including attempts | Audit volume, completions and accuracy |
| [landed.sqlite](runtime/stats/landed.sqlite) | Nine landed counts, knockdowns, reversals and control seconds | Inspect recorded outcomes without attempt columns |

Both files have the same two views. Use `fighter_rounds` for one row per recorded fighter-round or `fight_totals` for a summary per fighter and fight. Filter on `eligible = 1` to reproduce the model cohort. A fight without round data still has two summary rows with zero rounds recorded and null measurements. Each incomplete measurement stays null in the totals. Join the archives on `fight_id, side, round_no` for rounds and `fight_id, side` for totals. This works even for missing fighter IDs. The archives are derived outputs. Apply corrections to the source and rebuild.

For example, run this query in either file.

```sql
SELECT round_no, fighter, significant_landed, takedowns_landed, control_seconds
FROM fighter_rounds
WHERE fight_id = 'e262f5e588b149a6'
ORDER BY round_no, side;
```

The GSP scorer [pools 12 historical allocations into six scoring curves](docs/ENGINE.md). It retains target and position counts, scores significant volume once and awards diminishing credit for additional actions. Recording an attempt, miss or accuracy percentage adds no points to either side. The archives refresh through the same build as the weekly collector, with no new cloud destination.

## Job boundaries

- `pipeline/prepare.py` checks the original archives and uses corrected decision rows. `pipeline/stat_archives.py` adds searchable fighter names and fight totals to the round archive and derives the landed database. It checks eligible landed records against the Java input. Only eligible fights enter the published model.
- `pipeline/build.py` stages, scores, checks and atomically replaces runtime/serving.sqlite. The published release identifier and data snapshot identifier are distinct. See runtime/report.json and runtime/builds/<build_id>/private/weights.tsv.
- `engine/` holds the GSP Java sources. Calibration, performance, judging, duration-weighted careers, division summaries and Elo run here. Ratings use standard Elo. A fighter needs three rated bouts for a published division rank. One appearance leaves that division provisional.
- `pipeline/evaluate.py` compares later official results with stored verdicts. These are historical agreement measurements.
- [Warehouse guide](warehouse/README.md) covers the three S3 locations, manifest, Snowflake stage templates, dbt build, and exported Java input. The remote path is inactive. Never enable cloud connections or additional AWS products without approval.

## Optional future network operations

Do not run these switches without the required feed or cloud approval. There are no startup hooks. The collectors use UFCStats, its Greco1899 mirror, Fight Canon, UFC.com scorecard articles, MMA Decisions and the UFC Record Book. The original project’s Python feed environment has Beautiful Soup and DuckDB. Set JUDGE_FEED_PYTHON to another compatible interpreter if needed.

```sh
.venv/bin/python -m pipeline.weekly --fetch-approved --watch
```

An immediate refresh seeds private copies in runtime/feeds and checks every seven days while the process is alive. Omit --watch for a single refresh. Rebuild those copies with `.venv/bin/python -m pipeline.build --source runtime/feeds`. Unresolved scorecards stay out of the round-level judge comparison. Changes to previously entered data need review. Network updates do not publish to S3.

For a future approved upload, supply three distinct existing private bucket names via JUDGE_ALL_BUCKET, JUDGE_DECISION_BUCKET and JUDGE_ROUND_BUCKET. Use an interpreter with the original boto3 dependency. The opt-in command is `python3 -m pipeline.s3 --upload-approved`. It publishes six compressed tables and the shared manifest last. This creates no buckets, permissions or other infrastructure. No engine or credential files enter the data buckets.

Once the approved dbt build passes, export warehouse/export_java.sql to a UTF-8 TSV with LF endings as documented. `.venv/bin/python -m pipeline.build --warehouse-input FILE` consumes only an export identical to the valid local projection from the same source. A failed comparison leaves the published database untouched.

## Scorecard checks

The collectors match events and fighters. Before Java scoring, SQL preparation checks entries by fight ID, fighter order, judge, round and total. The original UFC sheet has priority over a caption. Reviewed transcriptions, ordered fighter IDs, source links and image hashes live in `pipeline/sources/reviewed_cards.json`. The scorer never reads this file.

Fight Canon carries upstream MMA Decisions or UFC.com records. Copies of the same source count once. UFC.com article text can confirm a winner and a set of totals. Named panels require three judges and complete rounds. When only one usable source exists, its evidence is labeled. When judge assignments conflict but both sources agree on the totals for the two fighters, the dashboard shows unnamed cards. The model and official result stay visible separately.

Each build creates `runtime/builds/<build_id>/review.md` listing inspected sheets and remaining discrepancies. The serving database retains `card_checks` for each decision. The private feed keeps rejected panels in `scorecards.sqlite` and supplementary observations in `checks.json`. The article and Record Book checks cover a subset of fights. A matching mirror row confirms consistency with the mirror only.

Replay the supplementary sources offline using `../4thJudge/.venv/bin/python3 -B pipeline/sources/refresh.py --offline runtime/feeds`, followed by the local build. To inspect a fight, search by UFCStats fight ID or choose the meeting number and event after searching by name. Use `.venv/bin/python -m api.server --dashboard-only --port 8444` for a separate local instance while another server is running.

## Recovery

The encrypted backup covers approved source file types, documentation and a self-contained release including the private Java inputs, outputs and serving SQLite file. It omits credentials, Git metadata and Python environments. The executable checkout, locally materialized databases and guides remain readable by the owner. Keep the separate key private and maintain an independent secure copy. Losing it makes that backup unrecoverable.

```sh
.venv/bin/python -m pipeline.seal verify runtime/recovery/gsp.t4j
.venv/bin/python -m pipeline.seal recover runtime/recovery/gsp.t4j --destination runtime/restored.zip
```

Recovery creates a new unencrypted ZIP and refuses to overwrite files. Extract only into a separate private directory. To bring up a recovered API, copy release/serving.sqlite to runtime/serving.sqlite in the restored checkout and run `.venv/bin/python -m pipeline.credentials` after recreating its environment. For reproduction, compile engine/*.java and supply release/input.tsv to Main. The key defaults to ../.fourthjudge-keys/gsp.key, overridable with --key-file. No key or token belongs in Git.

## Private documentation

- [Original operating guide](docs/GSP-operating-guide.docx) covers the earlier scoring system. Use the engine reference below for current weights and calculations.
- [Job cadence, measured stages and outputs](docs/Agent-schedule.xlsx)
- [Engine formulas and data contract](docs/ENGINE.md)
- [Examples for every GET route](docs/API-examples.md)
- [OpenAPI schema](docs/openapi.json)

The separate failure-injection suite uses temporary directories and an existing built release. Run `.venv/bin/python -m unittest tests.test_safety -v`. It verifies the previous serving database remains unchanged when an export is mismatched or the scoring stage stops, and rejects tampered archives.
