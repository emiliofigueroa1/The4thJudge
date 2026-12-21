# Fight data ingestion

Run these commands from the project folder with both SQLite archives present.

```sh
python3 ingestion.py
python3 -m json.tool ingestion-data/all-fights/v1/latest.json
```

The first command exports existing records without fetching new fights. Running the dashboard normally or running `python3 collector.py --watch` also exports at the end of each sync, including the initial run and subsequent six-hour checks. Start one collector at a time. A stopped or sleeping computer cannot run scheduled checks. To include a manual edit immediately, run the export again.

## What a release contains

| Local folder / logical bucket | Source | Contents |
|---|---|---|
| all-fights | all_fights.sqlite | All methods and the full profile catalog |
| decisions | ufc.sqlite | Unanimous, split and majority decisions, linked events and profiles, including local corrections |

Each dataset contains events, profiles, fights, participants, rounds and edits. Every compressed JSON Lines file holds a complete table, with one JSON object per row. Times and statistics retain the SQLite values and unknown fields stay null. These are records parsed by the collector. Original web pages, sync logs, calculated views, Elo and scoring artifacts are outside this export.

Read `all-fights/v1/latest.json` once. For each dataset and table use the listed key in the corresponding bucket, verify the SHA-256 of the compressed bytes, decompress, then check the row count. Loading every object under a table prefix would duplicate older releases. Future warehouse loads should record the release ID and load only the referenced snapshots. Never append a full replacement table to its previous version.

A release ID is the SHA-256 of the manifest bytes. The manifest is saved under `v1/releases/<id>.json` in all-fights. Table keys include content hashes. Both datasets share one publication pointer, updated last. If a write fails, the previous release stays readable and the next sync retries. The log records a failure type. Run the standalone export for a full traceback. Unchanged data produces no new objects. A change to one row rewrites its table, which keeps the initial implementation simple at this size. Older releases accumulate until explicitly retired.

The decision archive must contain exactly the decision fight IDs in the full history. Both sources must have intact foreign keys and two participants per fight. The checks allow missing stats from the original source. A release records input data only. Reproducing a model result also requires its code version, parameters, scoring weights, date cutoff and any Elo state or replay rules.

## Round evidence

The third logical bucket, `round-evidence`, has an independent `v1/latest.json` pointer. Verified fighter rounds include the mirror revision in their source URL. Individual judge scores include the upstream build, fighter IDs, date, score and source. Join on fight ID and round number, preserving side and judge. The collector retains records since 2010. The third bucket exports 2011 onward. See [Modern scoring](MODERN.md).

## Optional deployment

The base export uses the standard library. The scorecard collector requires DuckDB from requirements.txt. Install the optional SDK in a supported Python virtual environment and run the tests before deployment. The S3 tests use stubbed SDK responses.

```sh
python3 -m pip install -r requirements-aws.txt
python3 -m unittest discover
```

Use a dedicated AWS profile with temporary credentials. Keep credentials outside the repository. Review costs and the target account before deploying. The following commands create real AWS resources and require the AWS CLI. Set AWS_PROFILE and AWS_DEFAULT_REGION in the shell first.

```sh
aws sts get-caller-identity
aws cloudformation deploy --stack-name fourthjudge-ingestion \
  --template-file s3-buckets.yaml --capabilities CAPABILITY_IAM
aws cloudformation describe-stacks --stack-name fourthjudge-ingestion \
  --query 'Stacks[0].Outputs' --output table
```

The stack creates three private, encrypted, versioned buckets with generated names. It also creates a managed policy for the publisher and leaves it unattached. Attach the output PublisherPolicyArn to the designated publisher role, then use that role's profile for uploads. The policy allows listing the full and round evidence buckets, reading their current pointers and writing under v1 in all three buckets. Readers require separate access. The buckets are retained when the stack is deleted. Retained files and versions can incur charges.

After bucket versioning has propagated, use the output values in the same shell as the collector.

```sh
export JUDGE_ALL_BUCKET='replace-with-AllBucket'
export JUDGE_DECISION_BUCKET='replace-with-DecisionBucket'
export JUDGE_ROUND_BUCKET='replace-with-RoundBucket'
export JUDGE_S3_ENABLED=1
python3 ingestion.py
python3 evidence.py
```

The first upload publishes the current data. Earlier local releases remain local. Use one publisher machine per bucket pair. Later uploads skip unchanged keys, assuming immutable objects are retained. Keep lifecycle deletion disabled for referenced data. A concurrent pointer change causes the upload to fail rather than overwrite it. Investigate a conflicting publisher before retrying. Set `unset JUDGE_S3_ENABLED` and restart the collector to return to local-only mode. The Finder launcher does not inherit settings from an interactive terminal.
