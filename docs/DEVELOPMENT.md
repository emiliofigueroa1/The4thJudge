# Local development

Run the commands below from the repository root. Use Python 3.12, JDK 17, Node 24 with npm, and zsh. The launchers target macOS. The tests use local files and loopback networking.

## First checkout

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(cd frontend && npm ci)
./verify.command --fixtures
```

Set `JAVA_HOME` to a JDK with both java and javac if needed. [The environment script](../scripts/environment.zsh) accepts absolute executable paths in `JUDGE_PYTHON`, `JUDGE_FEED_PYTHON`, `JUDGE_NODE` and `JUDGE_DBT_PYTHON`. Older installations can reuse adjacent Python environments. Use separate environments for dbt and the application.

## Build from existing local data

A checkout contains source only. For historical results supply a consistent set of the four source files to [the builder](../pipeline/build.py).

| File | Purpose |
| --- | --- |
| `all_fights.sqlite` | Full fight records including finishes |
| `ufc.sqlite` | Decision records |
| `round_stats.sqlite` | Per-corner observations by round |
| `scorecards.sqlite` | Judge evidence and source information |

Use `--source` to select a directory explicitly. With no argument the builder prefers `runtime/feeds` when it contains `checks.json`, then falls back to `JUDGE_SOURCE` or the repository root. Keep the feed checks with their matching files. See [operations](GSP.md) for source refresh instructions.

```sh
.venv/bin/python -m pipeline.build --source /path/to/local/feeds
.venv/bin/python -m pipeline.evaluate
```

A successful build publishes a serving database and matching artifacts under `runtime/`. Keep the build directory referenced by the release ID. Copying only `serving.sqlite` leaves the app without matching rounds and lab data. Never edit a generated release to correct evidence. Fix the source, rebuild and compare the output. Source changes including formatting can change the build ID even if scores are identical. Reviews stay attached to the release they describe.

## Run the site

Open **Start Replay.command** or run the following commands.

```sh
cd frontend
npm run build
npm start
```

Open [port 3007](http://127.0.0.1:3007/). Stop that process with Control-C before editing with `npm run dev` on port 3008. Both modes use the same Next build folder. The site reads SQLite directly. The [script API](../api/README.md) runs separately.

## Developer access

1. Open **Developer Key.command** in the repository root. On first use it generates a random 32-byte key in `runtime/apex-state/access.key` with owner-only permissions. Later runs show the existing value in Terminal. Keep it out of messages, screenshots and commits.
2. Choose **Dev** at the lower left of the archive. On narrow screens look for the key icon. Paste the value and choose **Unlock lab**.
3. Use **Lock lab** to clear the browser cookie when finished. The signed, HTTP-only, same-site session expires in four hours and is bound to the host and port. To invalidate all sessions, move the key file to a secure location outside the checkout and run the command again.

This gate controls the Next.js lab and research responses. People with filesystem access can read local files. The GitHub source remains public. Keep the website on loopback and do not forward it through a tunnel. The API uses separate credentials. See [The Apex](APEX.md) for the review process.

## Before a release

Initialize local API credentials, install the AWS client for offline mock tests and set up the dbt environment for the full [verification run](TESTING.md).

```sh
.venv/bin/python -m pipeline.credentials
.venv/bin/python -m pip install -r legacy/requirements-aws.txt
python3.12 -m venv .venv-dbt
.venv-dbt/bin/python -m pip install -r warehouse/requirements-dbt.txt
./verify.command
```

Keep credentials, raw data, snapshots, generated weights and reviews under ignored paths. Check the staged diff before pushing. A Git push publishes the source only.
