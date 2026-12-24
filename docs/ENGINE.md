# The4thJudge · Completed actions and control

This private reference describes the current Java scorer. Each fighter earns an independent score from 0 to 100. The two scores can sum to any value from 0 to 200. The API exposes results. The weights and calibration stay local.

## Code path

| Source | Required input | Operation | Private output |
|---|---|---|---|
| Fight.java | Chronological TSV, two rows per round | Validate pairing, dates and identity, sum counts and elapsed time | Fight and Round records in memory |
| Calibration.java | Pre-2024 totals | Estimate direction-of-win frequencies and cap percentiles | weights.tsv |
| Performance.java | Two sides, time and calibration | Score 12 observations from the full set of 22 | Two independent values out of 100 |
| Judging.java | Complete fight | Score every eligible performance and tally rounds only for decisions | scores.tsv, verdicts.tsv |
| Careers.java | Whole performances, round measurements | Pool time by fighter, globally and in each division, and summarize five-minute rounds | careers.tsv, division_stats.tsv |
| Ratings.java | Date, IDs, division, official result | Update independent Elo pools by event day | ratings.tsv, history.tsv |
| Main.java | All records in one release | Run these stages and write tab-separated output files | One private output directory |

## Observations versus features

The input uses knockdowns, submission attempts, reversals and control seconds plus landed and attempted values for nine pairs. Those pairs are significant strikes, total strikes, takedowns, head, body, leg, distance, clinch and ground. The last six pairs count significant strikes by target or position. Their totals overlap. They must never be added together to estimate total strikes.

The 12 scored observations come directly from the feed. A landed count already excludes misses. There is no subtraction of misses, credit for attempts or adjustment for accuracy, defense, fatigue or cardio. The full feed remains available for data validation, fighter profiles and division summaries. Division summaries use complete five-minute rounds. The [local SQLite archives](../README.md#local-statistics) include all methods and all available round lengths.

## Reference weights

These are the post-cutoff weights on this release. A cap is the pace that earns the full factor weight, expressed over 15 minutes. The control cap uses seconds. The exact values for each build are in `private/weights.tsv`.

| Factor | Points | Cap per 15 min | Higher value won | Wins / comparisons |
|---|---:|---:|---:|---:|
| Significant strikes landed | 11.83 | 200 | 78.57% | 2,592 / 3,299 |
| Significant strikes landed on the ground | 11.57 | 31.0976 | 77.85% | 2,045 / 2,627 |
| Significant strikes landed to the head | 11.45 | 77.4 | 77.50% | 2,522 / 3,254 |
| Total strikes landed | 11.44 | 207 | 77.48% | 2,574 / 3,322 |
| Knockdowns | 9.14 | 1.9523 | 70.94% | 432 / 609 |
| Takedowns completed | 8.87 | 6 | 70.16% | 1,839 / 2,621 |
| Control time | 8.63 | 622 | 69.49% | 2,255 / 3,245 |
| Significant strikes landed at distance | 7.81 | 91.0843 | 67.16% | 2,184 / 3,252 |
| Significant strikes landed in the clinch | 6.34 | 25 | 63.00% | 1,813 / 2,878 |
| Significant strikes landed to the body | 5.91 | 28.8 | 61.77% | 1,947 / 3,152 |
| Significant strikes landed to the legs | 4.69 | 25.9424 | 58.30% | 1,808 / 3,101 |
| Reversals | 2.32 | 1.2784 | 51.58% | 359 / 696 |
| **Total** | **100.00** | | | |

All 12 measures from the landed archive cleared the cutoff. The limit of 16 applies to directly recorded measures. Submission attempts stay in the full archive. The higher-value column describes the share of comparable decisions won by the fighter with the larger count or duration. Ties and missing observations are excluded separately for each statistic.

## Equation

For fighter `f`, let `x[f,i]` be the recorded value for factor `i`, `T` the elapsed seconds, `C[i]` the cap, and `w[i]` the weight in points. Use the same set `M` of measurements present for both sides.

```text
credit[f,i] = min(1, 900 × x[f,i] / (T × C[i]))
score[f]    = 100 × sum over M of (w[i] × credit[f,i]) / sum over M of w[i]
```

With all 12 measurements available the denominator is 100. In a 300-second round, takedown credit is `min(1, completed / 2)`. Zero completions on 15 attempts earns 0. One completion on 1 or 15 attempts earns 4.435 points before rounding for display. Two or more earn 8.87. A missing value removes that factor for both fighters. An observed zero keeps it in the denominator. If no usable weight remains the build fails.

## Reproducible calculation

1. For each of the 12 recorded measures, compare whole-fight totals across decisions with a winner before January 1, 2024. Count comparisons with unequal measured values as N. Count wins by the higher side as W. When scoring an older decision, exclude its own outcome from W and N. The factor selection and caps remain retrospective.
2. Convert W / N to a percentage rounded to two decimal places with ties to even. No comparisons give zero weight. Select up to 16 measures at or above 45%, starting with the highest percentage. Break exact ties in the order of the Java factor list. The raw weight is the percentage minus 45. Exactly 45% gives zero points. Divide each raw weight by their sum, then multiply by 100 points. Allocate hundredths by rounding down and awarding the remaining hundredths to the largest fractional remainders in stable order. This replaces the earlier nine-factor intermediate allocation of 4,550 units. Each older decision gets its own selection and weights after excluding its result.
3. Compute caps from all eligible pre-cutoff bouts lasting at least 300 seconds, including finishes. Normalize each measured total to a 900-second pace. Take the nearest-rank 95th percentile, except significant and total strikes landed use the larger of 200 and the 99th percentile. The one-based percentile index is the ceiling of the percentile fraction times the number of values. A zero cap falls back to the observed maximum, then one.
4. Apply the equation separately to the whole fight and, for decisions, to each round. The performance step uses no names, division, prior record, ratings, judge scores or corner.
5. Tally one vote per higher round score. A gap below 1e-9 is even. Equal tallies give a draw. Whole-fight alternatives stay private in round 0 in scores.tsv. The API omits those rows. Only finished decision bouts have a statistical card.
6. Career performance is the sum of each whole-bout score multiplied by its duration divided by total duration. Counts use measured exposure per metric. A short stoppage has less influence on the career average than a full bout. Fight length does not multiply the Elo change.
7. Start both global and division ratings at 1,500. Compute expected = 1 / (1 + 10^((opponent − own) / 400)). Add 32 times (actual − expected), where actual is 1, 0.5 or 0. The other fighter receives the opposite adjustment. No contests give zero change. Batch all same-day adjustments from the opening rating and publish day-end values. No lighter or heavier division results enter a specific division. Fewer than three rated appearances means provisional. Other always stays unranked.

## What changed on the historical replay

The new model adds clinch strikes landed, leg strikes landed and reversals to the previous nine factors. With source records and eligibility held fixed, 246 of 4,145 decision verdicts changed. Official panels and Elo histories stayed identical. Of 736 later decisions with a winner, 28 moved into agreement with the official result and 19 moved out.

| Compared with official results since January 2024 | Original 22 | Previous 9 | Current 12 |
|---|---:|---:|---:|
| Decisions with a winner | 617 / 736 (83.83%) | 611 / 736 (83.02%) | 620 / 736 (84.24%) |
| Split decisions | 82 / 130 (63.08%) | 84 / 130 (64.62%) | 86 / 130 (66.15%) |
| Rounds with a three-judge panel and majority | 1,952 / 2,338 (83.49%) | 1,960 / 2,338 (83.83%) | 1,973 / 2,338 (84.39%) |

These are historical agreement rates. Judges supplied the training outcomes, and the later comparison set has already been inspected. Reserve future events for independent evaluation. Several factors still overlap. A significant head strike on the ground counts as significant, head, ground and total. The feed cannot establish damage severity or explain why a fighter slowed down.

## Verification

Run `./verify.command` from the private repository. The tests recompute reference weights from the landed SQL totals, check the 45% threshold and 16-factor ceiling, and change attempted counts while holding completions fixed. A second replay blanks all ten attempt columns in a temporary copy of the Java input. It checks the same weights, verdicts, round and fight scores, career performance and Elo. Separately, SQL tests compare the shared measurements in the two archives, including missing observations. See `runtime/report.json` for the active build ID and `runtime/builds/<build_id>/private/weights.tsv` for the precise calibration. Keep these files private.
