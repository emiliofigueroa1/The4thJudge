# The Apex

Open **Developer Key.command** in the project root. Select the key in the lower left of the archive and paste the value into **Unlock lab**. The session lasts four hours. Use **Lock lab** to exit and reload the lab after a new build. See [local access and key rotation](DEVELOPMENT.md#developer-access).

## Review workflow

1. Open **Alerts** and choose **Inspect evidence**. A factor alert loads the corresponding experiment. The sensitivity alert loads the sensitive decisions. The interaction alert opens **Reliability**.
2. In **Experiments**, turn factors off or on. Select **Archive** to reproduce the historical scorer, or **Walk-forward** to refit using only dates before each test year. Choose **Division**, **Year** or **Decision type** to compare groups.
3. Use **Inspect fights** to see changed decisions. Each row shows the all-six call, the selected configuration's call and the official result. The linked fight shows the original scores. A sensitive fight can have the same call under both configurations.
4. Return to **Alerts → Review**. Save a status of pending, retest, rejected or approved for follow-up. Approval requires a note and an explicit checkbox. You can also log a separate review for any configuration at the bottom of Experiments.
5. Filter Alerts by approved to find follow-up work. Approval records a local research decision. A scoring change, release, commit or push still needs its own implementation and authorization. No formula or Git branch changes when a reviewer clicks Save.

## What runs

The standard offline pipeline command is `python -m pipeline.build` in the project's configured Python environment. No network access or new scheduler is required. Every complete build runs the monitor, including builds triggered by the existing weekly refresh when activated. No background polling or external notifications were added.

- **engine/ApexMonitor.java** replays completed decisions, tests stability and generates alerts and group bootstrap intervals. It checks the reference verdict against each published decision.
- **pipeline/apex.py** reads the checked judge votes and interaction comparisons, runs the Java monitor and builds `runtime/builds/<release>/apex.sqlite` before publication. An audit checks every sensitive baseline fight against the independent one-unit analysis. A failed build leaves the prior release active.
- **frontend/lib/apex.mjs** pairs the lab cache with the live release. The local GET endpoint serves results, anonymous cases and filterable fight lists. The browser never submits a scoring formula.
- **frontend/app/reviews.js** handles same-origin local review writes separately from the read-only API. **runtime/apex-state/review.sqlite** stores statuses, review history and locked ballots. Each snapshot has its own reviews. Earlier records remain on disk and do not automatically approve new results.

Run the website on loopback only. Anyone with access to this local app can leave a review. Reviewer IDs are labels, not authenticated identities. The review file and data caches are ignored by Git.

## Statistical interpretation

The six factors in order are significant strikes, other strikes, knockdowns, successful takedowns, control seconds and reversals. Each occupies one bit of a configuration number, starting at 1 and ending at 32. The full model is 63. All 63 nonempty combinations are cached.

For each round, let d be the sum of the retained red credits minus the sum of the retained blue credits. Let W be the total available budget and K the retained available budget. The test margin equals d × W / K. The usual tie tolerance and round tally apply. If K is zero, that bout is excluded from both arms of the comparison. Missing counts never become zeros. The selected subset keeps the original relative weights.

Archive uses the deployed historical calibration and is descriptive. The walk-forward run trains the budgets and curve references again before January 1 of each test year from 2018 onward. This includes eligible historical finishes for the existing reference curves. All six and the selected factors are compared on the same completed decisions. An individual judge round counts once per recorded judge. Draws count as distinct outcomes. These measure agreement, not objective correctness.

Stability asks whether removing one unit of any one positive non-time scoring category in one round changes the decision, including transitions to a draw. With monotone awards, the largest point loss per corner suffices for each round. Only the single most consequential round change is applied. Control seconds are excluded from this particular unit test.

Reliability reports paired changes in agreement after 10,000 event-level bootstrap samples, holding the fitted scales fixed. Next-round experiments instead measure reduction in absolute strike-count error, learned before 2022, with separate resampling by event and responding fighter. See [the interaction analysis](INTERACTIONS.md). The displayed intervals are exploratory, without correction for screening multiple configurations. Validate a new idea on fresh data before changing the scoring rule.

The Java monitor flags a nonzero one-unit-sensitive population, verdict changes after removing any one factor, positive walk-forward differences whose interval excludes zero, and the evidence status of the seven response adjustments. Alert counts are per snapshot. An omission alert identifies a consequence even when agreement becomes worse.

## Blind review

The cache draws 25 unanimous decisions, 25 split or majority decisions, 25 disagreements and 25 agreements sequentially without replacement when enough exist. It shuffles the order and the A/B side mapping. The normal review screen conceals names, score and official outcome until submission. Each ID has one locked ballot per case. A tie contributes zero to the vote margin. Any unsure round leaves the case inconclusive. The summary excludes inconclusive cases.

This is a manual review of aggregate statistics. The deliberate oversampling, repeated reviewers and shared inputs mean that agreement here is not an independent estimate of judging accuracy. The stored data cannot replace independent video review.

## Verification

Run `python -m unittest tests.test_apex tests.test_interactions tests.test_release tests.test_safety` from the project root in the pipeline environment. Run `node --test tests/*.test.mjs` inside frontend with the project Node runtime. The review tests write only to a temporary directory.
