# GSP · Snowflake and dbt

**Local status** — This directory contains a Snowflake project and offline tests. Running the local app does not connect to S3 or Snowflake. The Python pipeline uses the same eligibility and feature projection SQL against local staging views. The Java engine owns all scoring and rating logic.

## Follow one release

1. Python prepares compressed JSON Lines with one row per record. Each logical bucket has the same release path, `v1/releases/<release_id>/`. The release ID is 64 lowercase hexadecimal characters.
2. The all-fights bucket holds `fighters`, `fights`, and `participants`. Decisions holds `decisions` and `judge_rounds`. Round-evidence holds `rounds`. Each table uses the suffix `.jsonl.gz`. The final object in all-fights is `manifest.json`.
3. [Snowflake external stages](https://docs.snowflake.com/en/sql-reference/sql/create-stage) point to those buckets. A Snowflake **database** stores the imported tables. A **virtual warehouse** supplies the compute to import, join and test them. Compute use and retained storage may incur charges. Configure auto-suspend separately if approved.
4. dbt reads the selected manifest, then materializes the six objects as a Snowflake table of JSON records. [Staged-file metadata](https://docs.snowflake.com/en/user-guide/querying-metadata) restricts each branch to one exact key. The release test checks table counts, bucket names, keys and hash syntax. Verify SHA-256 on the compressed bytes during publication. Snowflake's parsed JSON cannot verify the compressed byte stream.
5. Six staging tables expose the source columns. A build replaces each table in a release-specific schema. Rerunning the same release does not append duplicates. Other releases stay isolated. Retain only the schemas required for reproducibility.
6. `eligible_fights` requires two distinct fighter IDs, both sides in every expected round, equal positive elapsed seconds and an acceptable audit. A legacy exception covers pre-2010 rounds. One flagged or unaudited round excludes that entire fight. The raw rows remain available.
7. `fct_java_input` contains 31 columns in the order expected by Java. It includes finishes. The round scores and official judge cards stay separate. `mart_decisions`, `mart_rounds` and `mart_judge_rounds` expose eligible decisions. `mart_fighter_history` includes all eligible outcomes.
8. Accept a new release only after every test succeeds. No partial build should replace a previous serving snapshot.

## Offline checks

From the repository root, run `python3 -B warehouse/check/test_projection.py -v`. This tests the SQL joins on in-memory fixtures with SQLite. Examples include a partial last round, an absent scorecard, a broken panel, unmatched IDs and missing round data.

With the isolated dbt environment installed, run `.venv-dbt/bin/python -B warehouse/check/parse_offline.py`. It uses a dummy account, local temporary paths and disabled usage reporting. A successful parse verifies the dbt graph and syntax only. It does not submit Snowflake queries.

## Future operator steps

Cloud execution requires separate approval. These instructions assume the three populated S3 buckets, a Snowflake account, a database, an authorized warehouse and existing, limited Snowflake read integrations. No access keys belong in this directory.

1. Substitute approved database, bucket and integration names in a private copy of `setup.sql`. Inspect the stage locations before executing it in Snowflake. If no integration exists, stop and discuss the required permissions before enabling another service.
2. Place a copy of `profiles.yml.example` at `~/.dbt/profiles.yml` or use a separate profiles directory. Preserve any existing profiles. Set `SF_ACCOUNT`, `SF_USER`, `SF_ROLE`, `SF_WAREHOUSE`, `SF_DATABASE` and `JUDGE_RELEASE_ID` in your session. The example uses [interactive browser sign-in](https://docs.getdbt.com/docs/local/connect-data-platform/snowflake-setup). It requires a person for authentication. A non-interactive schedule needs a separately approved authentication plan.
3. With the dbt environment active, run `dbt --no-send-anonymous-usage-stats build --project-dir warehouse`. [dbt build](https://docs.getdbt.com/reference/commands/build) executes the model graph and data tests. Use a role permitted to read the landing stages and build in the selected isolated schema.
4. Select the correct `JUDGE_<release_id>` schema. Run `export_java.sql` in a read-only client and export UTF-8 TSV with lowercase field names and blank SQL nulls. Keep the query's explicit ordering. Confirm that the exported rows match the local Java input for the same release before switching the job's input. The local reference pipeline never invokes this cloud step automatically.
5. Keep the serving API limited to its local approved projection. Loader privileges, source snapshots, weights and the Java input stay outside the API.

The optional path is a batch process. It has no streaming service, additional AWS product, managed scheduler or cloud credentials.
