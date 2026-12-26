# Modern scoring

Use the model selector in the decision archive. Names are internal labels for versions. They imply no affiliation with the fighters. The order of future names is reserved in `modern.NAMES`. Historical recalculation uses the current snapshot for each recipe. Changing recipes does not restore an earlier database release.

| Model | Observation | Factors | Calibration target |
|---|---|---:|---|
| Royce Gracie | Whole fight | 28 | All historical decisions with a winner |
| Randy Couture | Whole fight | 34 | Decisions with a winner from 2011 onward |
| Matt Hughes | One round | 27 | Round winner according to at least two of three judges from 2011 onward |
| GSP | One round | 27 | Randy Couture decision weights and endpoints restricted to in-fight factors |

The two whole-fight scales also appear in the matchup view. The full career sample retains older appearances. The calibration cutoff filters training observations, while earlier decisions remain valid prior history. Elo retains its original calculation.

## Evidence and dates

Both collectors retain 2010 as a comparison year. January 2011 begins the first full calendar year after the [addition of UFC featherweight and bantamweight](https://www.ufc.com/news/ufc-adds-new-weight-divisions). The boundary is a modeling decision. Coverage, rules and reporting vary within the period. No previous bouts were removed.

Run `python3 evidence.py` after the base collector to refresh both feeds when due. A normal dashboard launch checks after each collector sync, refreshing weekly or when the fight count changes. The standalone commands `python3 round_agent.py` and `python3 scorecard_agent.py` force individual refreshes. Each accepts `--watch` for standalone use. Avoid running multiple schedulers. The monitoring process requires the computer and application to stay running.

- The round audit pulls the results and statistics CSVs from the same pinned revision of the [Greco1899 UFCStats mirror](https://github.com/Greco1899/scrape_ufc_stats). It checks 22 metrics per fighter per round against the all-fights archive. This is a consistency check on a shared source. Flagged fights are excluded from the new models. Newly collected bouts can be provisional pending the next audit. Editable decisions take precedence over the original data.
- The scorecard agent reads [Fight Canon](https://github.com/jadevit/fight-canon-db) data sourced from MMA Decisions and UFC.com. It checks both fighter IDs, fight ID, event date, panel completeness, unordered total pairs and the official vote. These checks cannot guarantee every individual round was transcribed correctly. The release table records excluded cases. Unavailable cards are never imputed. [UFC's official card archive](https://www.ufc.com/scorecards) is useful for primary-source review.
- The archive displays three individual cards where available. Two or more judges favoring one side set the round label. No majority means no training label. The statistical round comparison still works without a matched scorecard once the round model has calibration data.

## Weights and caps

Couture and Hughes use the existing [linear scoring formula](SCORING.md). The higher-value rate excludes missing pairs and ties. With p in percent rounded to two decimals, the raw weight is max(0, p - 45). Allocate 10,000 hundredths of a point proportionally by largest remainder. Round calibration uses actual judge votes, never the final fight outcome. Caps use all methods, including finishes, for observations lasting at least 300 seconds. A zero 95th percentile falls back to the observed maximum for rare events. The archive breakdown shows the maximum points, sample counts and full-credit endpoint. Counts use 15-minute pace even on a single round. Ratios range from zero to one.

Knockdowns, takedowns landed, submission attempts and reversals are counts. Takedown accuracy is successful takedowns divided by attempts. The defensive proxy is the fraction of opponent significant strikes and takedown attempts that failed, pooled by attempts. Zero attempts yield a missing ratio, with zero points under the existing scoring convention. Misses can reflect opponent mistakes. This proxy overlaps with opponent accuracy. Attempts alone cannot quantify how close a submission came to ending a fight.

Each round model excludes age, height, reach and all four decision-history variables. It counts round wins with equal weight, leaving equal scores even. It does not infer point deductions, 10–8s, 10–7s or an official 10-point scorecard. See the [ABC officials handbook](https://www.abcboxing.com/wp-content/uploads/2025/02/ABC-MMA-Officials-Handbook.pdf) for the criteria that would require additional evidence.

## GSP and Matt Hughes

GSP reuses the 27 in-fight shares from Couture. For each retained factor, multiply its points by 100 divided by the sum of retained points. Keep full precision and the same thresholds, direction and missing-data convention. Judge cards are displayed for review. Only Hughes uses the individual cards to fit weights.

For each round, the Java scorer applies the independent linear scales to both fighters. Counts are multiplied by 900 divided by actual round seconds. A five-minute round with 30 significant strikes therefore scores at 90 of the 200 cap. A single knockdown reaches the Couture cap in five minutes. The Hughes cap requires five at the current settings. This illustrates why changing thresholds can affect scoring even when two statistics have similar maximum points.

Each round won adds one to the tally. An equal round adds nothing to either side. The arithmetic mean of the round scores is shown separately. A large margin in a single round can determine that mean while leaving the opponent ahead on rounds won. The evaluation reports agreement using both approaches.

## Reproduction

Install requirements, collect the base databases, then run `python3 evidence.py`, `python3 modern.py` and `python3 evaluate_modern.py`. The last command fits percentages and thresholds through December 2023 and replays later completed bouts, leaving the dashboard models intact. It counts score ties as non-agreements. The full-data dashboard reports retrospective scores. All reported agreement measures compare against official results or judge votes. They do not establish independent judging correctness.
