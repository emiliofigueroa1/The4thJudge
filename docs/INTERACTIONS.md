# What can the fight record tell us?

Open **Fight details → Interactions**, then choose a round. The same view is available through **Deep Dive** after a replay. This analysis uses completed fights only. It has no path back into the score, awards, Elo or official result.

## An example you can check

In round one of Yan vs. O’Malley at UFC 280, the model gave Yan 34.17 points to 29.25. Removing the credit for his one successful takedown costs 2.83 points, which leaves Yan ahead. Removing five of his 19 significant strikes while keeping other categories fixed changes the model's round and fight winner. Removing four does neither. This is a property of the formula.

O’Malley landed 23 significant strikes, then 21. There was only one earlier comparison for Yan's takedown, so the dashboard withholds a comparison average. Yan landed 19, then 24 after absorbing 13 significant head strikes. Three qualifying earlier bouts with fewer than ten head strikes against him showed an average rise of 14. His observed rise was nine strikes smaller. No event order is available within the round. The same output change also follows other events, including leg strikes, and cannot be assigned to any single action.

## The exact scoring question

For each positive measured category and corner, Leverage.java recomputes the actual Java performance function using the same scale and duration after subtracting k units. One unit is a landed action or one second of control. Removing a significant strike reduces total landed by one too, leaving other strikes unchanged. Knockdowns and all other channels stay fixed. This is a change to a scoring input, without claiming the resulting sequence was physically possible.

- Let D equal the original red round score minus blue. The round vote v is its sign, with the scorer's existing tie tolerance.
- Let M be the number of red rounds minus blue rounds. For a simulated vote v′, the new fight margin is M − v + v′.
- The first k changing the vote and the first k changing the sign of the fight margin can differ. Either may be absent. A tie counts as a changed result.
- Scores increase monotonically with a single channel, so the Java search uses binary search. The independent test in tests/test_interactions.py checks every threshold by sequentially removing units and reconstructing the nonlinear points from the published curve and credits.

## What changed against this opponent?

Interactions.java walks the complete local input in date order. Each day enters history only after every fight that day has been analyzed. A comparison requires the same fighter, same division, same round number, 300 seconds, an earlier date and a different opponent. Unknown divisions are excluded. Full rounds from bouts ending in finishes are eligible. At least three prior bouts are required. This minimum is a display choice and does not guarantee precision.

For significant strikes, write landed L as attempts A times accuracy p. Subscript 0 denotes earlier mean attempts and pooled accuracy (sum landed divided by sum attempts). Subscript 1 denotes this round. The two contributions add exactly to L₁ − L₀.

    Volume contribution   = (A₁ − A₀)(p₁ + p₀) / 2
    Accuracy contribution = (p₁ − p₀)(A₁ + A₀) / 2

Both changes receive half the interaction term. If attempts are missing or accuracy is undefined the split is withheld. Attempts earn no score. The opposing fighter's historical strikes absorbed are shown separately. These calculations cannot separate intent, pressure, fatigue, injury or strategy.

## What happened afterward?

Measure the responding fighter's change in significant strikes from round r to r+1. Both rounds must last five minutes. The other corner's recorded activity in r defines the observation. The initial exploratory thresholds are one knockdown, one landed takedown, one reversal, 60 seconds of control, ten head strikes, five body strikes or five leg strikes. These are counts of recorded actions, not measures of damage or clinical thresholds.

An earlier comparison additionally requires the same transition, starting within five landed significant strikes of the observed starting value, and opponent activity below that event's threshold. The display shows the prior mean and observed range, not a confidence interval. An event's contrast is the observed change minus that mean. Several exposures can describe the same round. Never add the contrasts.

This design conditions on both the starting output and survival into a full next round. Those conditions may already reflect the event. Skills change over time and opponents differ. No adjustment here makes the comparison a causal effect. A round with a takedown and ten significant strikes can have all ten before the takedown or all ten after it. Even perfect counts alone cannot distinguish those histories.

## Validation and next measurement

Run `python -m pipeline.interaction_audit` against a built snapshot for the [coverage and holdout report](INTERACTION_RESULTS.md). The default split learns one average contrast per event before January 2022 and freezes it. Later fights are checked using only earlier personal histories, including earlier observations in the later period. The test asks whether the earlier offset reduces absolute error in later completed rounds. This is an exploratory historical check. It does not establish a universal ceiling, independence between rows, or causation.

The next useful input would be logged action times, positions before and after the action, and independently reviewed event labels. Start with a small, blinded set of completed bouts. Measure whether the same patterns occur in a fixed window before the event as well as afterward. A pattern already present beforehand is a warning against crediting the event for starting it.

The offline release build writes round_context, round_response and round_leverage. The read-only archive returns those as analysis.context, analysis.response and analysis.leverage for a selected completed bout. Side always identifies the fighter whose output or score is measured. In a response row the exposure belongs to the opposite side. No new service is needed.
