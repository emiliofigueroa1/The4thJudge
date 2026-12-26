# The4thJudge · Completed actions and control

This reference describes the current Java scorer. Each fighter earns an independent score from 0 to 100. The two scores can sum to any value from 0 to 200. The API exposes results. The archive API returns earned points. Generated calibration files stay on the local machine.

## Code path

| Source | Required input | Operation | Private output |
|---|---|---|---|
| Fight.java | Chronological TSV, two rows per round | Validate pairing, dates and identity, sum counts and elapsed time | Fight and Round records in memory |
| Calibration.java | Pre-2024 totals and rounds | Allocate budgets and learn five-minute reference values | weights.tsv and curves.tsv |
| Performance.java | Two sides, time and calibration | Award six nonduplicated categories | Two independent values out of 100 |
| Judging.java | Complete fight | Score every eligible performance and tally rounds only for decisions | scores.tsv, round_credits.tsv, verdicts.tsv |
| Careers.java | Whole performances, round measurements | Pool time by fighter, globally and in each division, and summarize five-minute rounds | careers.tsv, division_stats.tsv |
| Ratings.java | Date, IDs, division, official result | Update independent Elo pools by event day | ratings.tsv, history.tsv |
| Main.java | All records in one release | Run these stages and write tab-separated output files | One private output directory |

## Observations versus features

The input uses knockdowns, submission attempts, reversals and control seconds plus landed and attempted values for nine pairs. Those pairs are significant strikes, total strikes, takedowns, head, body, leg, distance, clinch and ground. The last six pairs count significant strikes by target or position. Their totals overlap. They must never be added together to estimate total strikes.

## Six awards from twelve historical inputs

The budget allocation still uses the original twelve comparisons. Sum the significant, head, body, leg, distance, clinch and ground allocations **before** scoring. Award that pool once on significant volume. A change of target or position alone cannot change the score under a fixed scale. The API retains each original count. The Java reader verifies both partitions when complete and rejects significant counts above total strikes.

Use the former total-strike budget for other strikes, computed as total landed minus significant landed. For example, 13 total and six significant yields six significant and seven other strikes. Knockdowns are distinct recorded outcomes. The feed cannot identify which strike caused one. Attempts and misses earn zero points.

| Category | Reference budget | Five-minute pace earning 90% | Positive calibration rows |
|---|---:|---:|---:|
| Significant strikes | 59.60 | 79 | 26,358 |
| Other strikes | 11.44 | 90 | 20,143 |
| Knockdowns | 9.14 | 4 | 1,060 |
| Takedowns landed | 8.87 | 6 | 9,044 |
| Control | 8.63 | 294 seconds | 19,167 |
| Reversals | 2.32 | 3 | 1,585 |
| **Total** | **100.00** | | |

These are the post-cutoff budgets with complete data. Reconstructing an earlier fight excludes its own official winner from the historical comparisons, so its budgets can vary slightly.

## Equation

For a measured value x over T seconds, reference R and budget w, Java computes the following quantities.

```text
pace = 300 * x / T
fraction = 1 - 10^(-pace / R)
points = 100 * w * fraction / sum(available budgets)
score = sum(points)
```

Java uses negative expm1 for numerical stability. A missing measurement removes that category for both sides. An observed zero stays in the denominator. Points are rounded only for display. The publishing step reconciles every decision score against its saved components within 1e-8. The Next.js Round stats view displays the resulting credits, plus raw target and position counts.

## Why six takedowns earn 90%

The archived sample through December 12, 2026 includes 32,508 full five-minute fighter-rounds across all methods. One fighter in one round counts once. Three or more takedowns occurred 1,060 times, five or more 95 times, seven or more 16 times and nine three times. The [UFC single-round record book](https://statleaders.ufc.com/en/round) lists nine, including Nurmagomedov against Trujillo in round three.

| Takedowns | Credit | Points out of 8.87 |
|---:|---:|---:|
| 0 | 0% | 0.00 |
| 1 | 31.87% | 2.83 |
| 2 | 53.58% | 4.75 |
| 3 | 68.38% | 6.07 |
| 4 | 78.46% | 6.96 |
| 5 | 85.32% | 7.57 |
| 6 | 90.00% | 7.98 |
| 7 | 93.19% | 8.27 |
| 8 | 95.36% | 8.46 |
| 9 | 96.84% | 8.59 |

Run `sqlite3 -readonly runtime/stats/landed.sqlite < docs/round_curve_audit.sql` to reproduce the counts and reference values. The percentile and the choice of 90% are design decisions. Rare actions have less data in the upper tail. These numbers measure frequency, not the severity of an action.

## Reproducible calculation

1. For each of the 12 recorded measures, compare whole-fight totals across decisions with a winner before January 1, 2024. Count comparisons with unequal measured values as N. Count wins by the higher side as W. When scoring an older decision, exclude its own outcome from W and N. The factor selection and caps remain retrospective.
2. Convert W / N to a percentage rounded to two decimal places with ties to even. No comparisons give zero weight. Select up to 16 measures at or above 45%, starting with the highest percentage. Break exact ties in the order of the Java factor list. The raw weight is the percentage minus 45. Exactly 45% gives zero points. Divide each raw weight by their sum, then multiply by 100 points. Allocate hundredths by rounding down and awarding the remaining hundredths to the largest fractional remainders in stable order. This replaces the earlier nine-factor intermediate allocation of 4,550 units. Each older decision gets its own selection and weights after excluding its result.
3. Use the nearest-rank 99.9th percentile of strictly positive, measured values in full 300-second rounds before January 1, 2024. Each side contributes separately. Include every eligible fight method, including earlier full rounds of finishes. Zeros still score zero. They are excluded only when locating the upper tail so rare events do not set their own reference to zero. The reference sets the 90% point on a smooth curve. The model retains the historical weights allocated in steps 1 and 2, combined as shown above.
4. Apply the equation separately to the whole fight and, for decisions, to each round. The performance step uses no names, division, prior record, ratings, judge scores or corner.
5. Tally one vote per higher round score. A gap below 1e-9 is even. Equal tallies give a draw. Whole-fight alternatives stay private in round 0 in scores.tsv. The API omits those rows. Only finished decision bouts have a statistical card.
6. Career performance is the sum of each whole-bout score multiplied by its duration divided by total duration. Counts use measured exposure per metric. A short stoppage has less influence on the career average than a full bout. Fight length does not multiply the Elo change.
7. Start both global and division ratings at 1,500. Compute expected = 1 / (1 + 10^((opponent − own) / 400)). Add 32 times (actual − expected), where actual is 1, 0.5 or 0. The other fighter receives the opposite adjustment. No contests give zero change. Batch all same-day adjustments from the opening rating and publish day-end values. No lighter or heavier division results enter a specific division. Fewer than three rated appearances means provisional. Other always stays unranked.

## Comparison on the same archived input

Compared with the previous twelve separately scored factors, 209 of 4,145 decision verdicts changed. The historical Java inputs and Elo histories were byte-identical. The source includes 8,914 eligible bouts and 26,042 decision fighter-round scores.

| Agreement since January 2024 | Previous linear scoring | Six curves |
|---|---:|---:|
| Decisions with an official winner | 620 / 736 (84.24%) | 614 / 736 (83.42%) |
| Split decisions | 86 / 130 (66.15%) | 89 / 130 (68.46%) |
| Rounds with a three-judge panel and majority | 1,973 / 2,338 (84.39%) | 1,960 / 2,338 (83.83%) |

These are historical agreement rates. Judges supplied the training outcomes, and we have inspected the comparison set. Independent accuracy remains unmeasured. A trial that redistributed all 100 points across six newly calibrated factors increased the takedown budget to 18.46 and agreed on 565 of 736 decisions. The shipped version preserves the past allocation so that consolidating strikes does not reallocate the sport's entire scoring budget.

## Verification

Run `./verify.command` from the private repository. The tests recompute reference weights from the landed SQL totals, check the 45% threshold and 16-factor ceiling, and change attempted counts while holding completions fixed. A second replay blanks all ten attempt columns in a temporary copy of the Java input. It checks the same weights, verdicts, round and fight scores, career performance and Elo. Separately, SQL tests compare the shared measurements in the two archives, including missing observations. See `runtime/report.json` for the active build ID and `runtime/builds/<build_id>/private/weights.tsv` for the precise calibration. Keep these files private.

## Retrospective interactions

Read [the comparison and sensitivity methods](INTERACTIONS.md) and [the historical checks](INTERACTION_RESULTS.md). These analyses leave the score untouched.
