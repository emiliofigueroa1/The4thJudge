# The Fourth Judge

**Explore a UFC fight round by round.** Search for a matchup, compare the official result with a statistical scorecard, and inspect what each corner landed. The archive also tracks how fighters’ Elo ratings changed over time.

[Browse the app guide](frontend/README.md) · [Set up a checkout](docs/DEVELOPMENT.md) · [Run the tests](docs/TESTING.md) · [Read the scoring rules](docs/ENGINE.md)

## Try a replay

With a local release installed, launch **Start Replay.command** on macOS. Open [The Fourth Judge](http://127.0.0.1:3007/) and search for `Yan vs O'Malley`.

1. Choose a fight. Use **Go** for the arcade replay or **Skip** for the result.
2. Select **Deep Dive** to inspect each round. Target and position are two ways to group the same significant strikes.
3. Open **Judges** to inspect the available scorecards. Use **Disagreements** to find other decisions where the results differ.

A replay uses fictional avatars to illustrate the outcome. It cannot reconstruct the order, force or effect of strikes from round totals. A disagreement is a reason to look closer. Agreement with judges measures how often the two verdicts match, and cannot establish whether either verdict was correct.

## How the archive works

```mermaid
flowchart TD
    A[All fights and decisions] --> P[Python collection and validation]
    B[Round statistics and scorecards] --> P
    P --> S[Local SQLite snapshots]
    S --> Q[SQL projections from dbt models]
    Q --> J[Java scoring, careers and Elo]
    J --> R[Versioned local release]
    R --> W[Next.js archive and rankings]
    R --> T[Read-only FastAPI service]
    R --> L[The Apex lab]
    L --> M[Local review notes]
```

- **Careers and ratings** use eligible fights across methods, including finishes. Division boards require a history in that pool.
- **Scoring** uses recorded actions to award up to 100 points per fighter per round in decisions. Attempts remain available for context. The archive displays the recorded winner for finishes.
- **The Apex** tests how sensitive results are to small changes. It requires a local developer key. Reviewing an alert cannot change a published result.
- **Storage** stays local by default. The [warehouse project](warehouse/README.md) includes S3 packaging and Snowflake/dbt templates. Serving a replay requires no cloud account.

## Repository map

| Directory | Start here |
| --- | --- |
| [frontend](frontend/) | Next.js app, React views, artwork, archive queries and browser-facing tests |
| [pipeline](pipeline/) | Source checks, release assembly, validation and packaging |
| [warehouse](warehouse/) | SQL transformations and offline checks |
| [engine](engine/) | Java round scoring, ratings, career history and research |
| [api](api/) | Separate local FastAPI service and classic dashboard |
| [tests](tests/) | Python suites, Java contracts and isolated website checks |
| [scripts](scripts/) | Interpreter selection for local launchers |
| [docs](docs/) | [Operations](docs/GSP.md), [API examples](docs/API-examples.md), [research](docs/INTERACTIONS.md), [results](docs/INTERACTION_RESULTS.md) and [lab guide](docs/APEX.md) |
| [legacy](legacy/) | Original prototype, collectors and earlier pipeline layout |

The scoring source is public. Databases, credentials, review decisions, generated calibration files and local releases stay outside Git. A fresh checkout can run [fixture tests](docs/TESTING.md) without the archive.
