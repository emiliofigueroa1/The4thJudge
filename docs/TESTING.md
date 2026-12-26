# Regression guide

Run these commands from the repository root after [setup](DEVELOPMENT.md). The runner stops on the first failing suite. It disables telemetry and uses offline fixtures for collectors.

| Command | Scope | Requires |
| --- | --- | --- |
| `./verify.command --fixtures` | API fixtures, input validation, source parsing, Java contracts, SQL projection, display logic and lab sessions | Python dependencies, JDK and Node |
| `./verify.command` | All fixtures plus release replay, archive checks, lab, local TLS, dbt parse and a production site build | Matching local feed and release, API credentials, npm dependencies, dbt and a free port 18443 |
| `cd frontend && npm test` | Node suites for archive, display, visitors and lab | Node and local release |

## How to investigate a failure

| Area | What should hold | Where to begin |
| --- | --- | --- |
| Input | A longer division name wins over a substring. Missing observations stay distinguishable from zero. | [Data contracts](../tests/test_contracts.py) |
| Evidence | A conflicting panel needs review. Keep both corners aligned before comparing scores. | [Consensus](../tests/test_consensus.py) |
| Java | Zero actions earn zero. Credit tapers. Target and position cannot multiply significant strike volume. | [Engine contracts](../tests/java/EngineContracts.java) |
| History | Keep decisions separate from finishes and preserve each date’s rating balance. | [Release contracts](../tests/java/ReleaseContracts.java) and [snapshot](../tests/test_snapshot.py) |
| Replay | Blank attempt columns in a temporary input. Compare verdicts, scores and ratings with the original. | [Replay](../tests/test_release.py) |
| Recovery | A failed build must preserve the last valid database. | [Failure injection](../tests/test_safety.py) |
| Visitor | Browse fights without lab evidence. Private responses must stay out of shared caches. | [Visitor tests](../frontend/tests/visitor.test.mjs) |
| Developer | Reject invalid, expired, cross-site and wrong-host access. Use a disposable key for the positive case. | [Sessions](../frontend/tests/developer.test.mjs) and [site](../tests/test_site.py) |
| API | Verify the local certificate, authentication, GET routes and decision filtering. | [TLS smoke test](../tests/live.py) |

The site suite compiles a separate Next application and starts it on an available loopback port. Its key and review directory are temporary. Use synthetic data to reproduce a bug before adding a regression case. Avoid replacing a failing expected value without checking the underlying fight and release.

## Manual release pass

1. Search for a matchup using both name orders and an apostrophe. Repeat with an empty result and clear the filters.
2. Check one decision, one knockout and one submission. Look for missing scorecards and compare the official and model labels.
3. Check a narrow phone layout and a desktop layout. Use Tab, Escape and reduced motion.
4. Open the key icon. Verify the locked view, sign in locally and lock the lab again. Keep real keys out of screenshots and test fixtures.

## Scope

Count named Python and Node cases once. The Java harness runs inside one Python test and reports its assertions separately. Coverage is grouped by behavior. There is no per-method coverage guarantee. Historical checks rely on known archive examples. A new data vintage may require reviewing those examples.

Local tests do not contact live fight sources, deploy a warehouse, upload objects, measure independent judging accuracy or validate video. The archived prototype has selected collector and storage checks. Its entire interface is outside the current website suite.
