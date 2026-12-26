# How much can the round archive explain?

Of 4,145 model decisions, 364 (8.8%) change winner or draw status if one recorded unit of a single non-time scoring category is removed in one round. This tests the scoring rule only.

1,837 of 33,946 event observations (5.4%) have three or more historical comparisons, spanning 889 fights. Events can overlap in the same round.

## Chronological check at 2022-01-01

For each event, learn the average difference from the matched baseline using only earlier dates. Freeze it and measure whether adding it reduces mean absolute error in later, already completed rounds. Personal histories advance strictly by date. Both errors use the same holdout observations and units of significant strikes. Positive improvement means lower error.

| Opponent recorded | Earlier n | Offset | Later n | Matched MAE | With offset | Improvement |
|---|---:|---:|---:|---:|---:|---:|
| body_landed | 227 | +0.52 | 143 | 6.76 | 6.76 | -0.01 |
| control_seconds | 176 | +1.69 | 100 | 8.65 | 8.63 | +0.02 |
| head_landed | 244 | +1.21 | 149 | 7.43 | 7.42 | +0.01 |
| knockdowns | 63 | +3.76 | 25 | 8.99 | 9.74 | -0.75 |
| leg_landed | 201 | +0.52 | 141 | 7.95 | 8.00 | -0.05 |
| reversals | 49 | +2.49 | 26 | 8.57 | 8.26 | +0.31 |
| takedowns_landed | 179 | +1.23 | 114 | 7.64 | 7.81 | -0.17 |

This is a descriptive check for repeatability. Small changes can reflect noise. The same fighters appear repeatedly, exposures overlap, and requiring two complete rounds excludes early finishes. No individual cause or estimate of damage follows from this check.
