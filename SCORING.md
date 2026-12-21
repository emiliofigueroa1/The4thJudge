# Fighter scores and career Elo

Each fighter starts at zero and earns up to 100 points independently.
The 28 weights set the maximum points available for each statistic.
A linear scale determines how much of each maximum the fighter earns.
The two scores can sum to more than 100. Neither is a win probability.

Decision winners determine the weights. All fight methods contribute to
scale thresholds and Elo. The selected division filters the roster.
The predictor pools performance across divisions. Career Elo follows fighters across
divisions.

## Scale B.1

For each statistic, count decisions with a winner and two known,
unequal values. Let n be that count and w the number won by the fighter
with the higher value. The monitor computes

    p = round(100 * w / n, 2) if n > 0 else 50
    a = max(0, round(100 * p) - 4500)
    c = 10000 * a / sum(a)

Floor each c, then distribute the remaining hundredths of a point in
descending order of fractional remainder, breaking ties in Java field
order. Divide the resulting integers by 100 to obtain weights W.
The 45% baseline sets weight size. The 50% boundary sets direction.

For input x and bounds L and H, the Java scorer computes

    f = min(1, max(0, (x - L) / (H - L)))
    points = W * f if p >= 50 else W * (1 - f)
    score = min(100, sum(points))

Missing inputs earn zero. Counts and control seconds use a 15-minute
pace of 900 * observed / elapsed_seconds. Accuracy and win rates are
fractions. Prior decision win rate is wins / (wins + losses), with 0.5
for an identified fighter with no prior wins or losses.

At this snapshot, 100 significant strikes landed in 15 minutes earns
6.47 * 100 / 200 = 3.235 points. A pace of 200 or more earns 6.47.
Over 25 minutes, 200 strikes gives a pace of 120 and earns 3.882.

## All 28 scales at this commit

The monitor recalculates these values. For N sorted observations,
P(q) is the value at one-based position ceil(q * N). Missing values
are excluded. Bouts under 300 seconds are excluded when fitting
in-fight thresholds but still count toward Elo.

- Default bounds are 0 and P(0.95).
- Significant and total strikes landed each use 0 and max(200, P(0.99)).
- Age, reach and height use P(0.05) and P(0.95).
- Prior decision win rate uses 0 and 1.
- If H <= L, try the observed maximum, then use 0 and max(1, H).

The table shows the higher-value win percentage and the input at each
end of the scoring scale. Values beyond either endpoint stay capped.
Control is in seconds, height and reach in centimeters, age in years.

| Statistic | Higher won | Points available | Zero credit | Full credit |
|---|---:|---:|---:|---:|
| significantStrikesLanded | 78.68% | 0–6.47 | 0 | 200 |
| significantStrikesLandedToHead | 77.68% | 0–6.28 | 0 | 79.27461139896373 |
| totalStrikesLanded | 77.65% | 0–6.27 | 0 | 207.19424460431654 |
| significantStrikesLandedOnGround | 77.30% | 0–6.20 | 0 | 30.393996247654783 |
| significantStrikesAttemptedOnGround | 76.34% | 0–6.02 | 0 | 44.26229508196721 |
| significantStrikeAccuracyToHead | 72.25% | 0–5.23 | 0 | 0.618421052631579 |
| totalStrikesAttempted | 71.53% | 0–5.09 | 0 | 263.1090487238979 |
| significantStrikeAccuracy | 71.37% | 0–5.06 | 0 | 0.6823529411764706 |
| totalStrikeAccuracy | 70.02% | 0–4.80 | 0 | 0.7954545454545454 |
| significantStrikesAttempted | 68.29% | 0–4.47 | 0 | 236.0 |
| controlTimeSeconds | 68.26% | 0–4.47 | 0 | 612.0 |
| significantStrikesLandedAtDistance | 68.04% | 0–4.42 | 0 | 94.29892141756548 |
| significantStrikeAccuracyAtDistance | 66.46% | 0–4.12 | 0 | 0.6025641025641025 |
| significantStrikesAttemptedToHead | 66.39% | 0–4.11 | 0 | 194.84536082474227 |
| significantStrikesLandedToBody | 61.74% | 0–3.22 | 0 | 29.0 |
| significantStrikesAttemptedInClinch | 61.09% | 0–3.09 | 0 | 33.0 |
| significantStrikesAttemptedToBody | 58.75% | 0–2.64 | 0 | 40.0 |
| takedownsAttempted | 58.70% | 0–2.63 | 0 | 12.796208530805687 |
| priorDecisionWinRate() | 57.92% | 0–2.48 | 0 | 1 |
| significantStrikesLandedToLegs | 57.62% | 0–2.42 | 0 | 26.0 |
| significantStrikesAttemptedAtDistance | 56.73% | 0–2.25 | 0 | 218.0 |
| significantStrikesAttemptedToLegs | 55.92% | 0–2.10 | 0 | 31.8 |
| priorDecisionWinStreak | 55.76% | 0–2.07 | 0 | 3 |
| priorDecisionWins | 54.54% | 0–1.83 | 0 | 6 |
| heightCm | 50.66% | 0–1.09 | 162.56 | 193.04 |
| reachCm | 49.09% | 0–0.79 | 200.66 | 165.1 |
| priorDecisionLosses | 46.48% | 0–0.28 | 4 | 0 |
| ageAtFightYears | 45.51% | 0–0.10 | 37 | 23 |

## Career Elo

Elo tracks results relative to opponent strength. Both rating histories
start at 1500 and run chronologically. Each uses its own start-of-day
ratings R and Ropp. S is 1 for a win, 0.5 for a draw and 0 for a loss.
No contests produce no change. Decisions and finishes use the same rule.

    E = 1 / (1 + 10 ** ((Ropp - R) / 400))
    m = (winner_score - loser_score) / 100
    K_standard = 32
    K_adjusted = 32 * (1 + min(0.25, max(-0.25, m)))
    delta = K * (S - E)
    R_next = R + sum(delta for the day)

The opponent receives the opposite change. Performance can move K
between 24 and 40. Draws use K = 32. Against equal ratings, a win by
10 model points earns 17.6 adjusted Elo and 16 standard Elo.

For the adjusted margin, freeze weights and thresholds at the end of
the previous calendar year. Use K = 32 until that history includes
200 decisions with a winner, or if elapsed time or round coverage is
incomplete. Only statistics known for both fighters contribute to this
margin. Current fight breakdowns use the latest scales and can differ
from the historical scores used for Elo. Peak Elo is the highest
adjusted end-of-day rating including the 1500 starting value.

## Interpretation

The decision percentages measure historical agreement with judges.
Correlated statistics can reward the same strike several times.
The weights alone cannot establish judging accuracy or remove bias.

See [calibration](ranking_monitor.py), [Java scoring](Scorer.java)
and [Elo replay](elo.py) for implementation details.
