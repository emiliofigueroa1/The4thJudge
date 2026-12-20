-- Each round has one row per fighter. The two sides follow source order.
SELECT date, round_no, fighter, significant_landed, significant_attempted,
       takedowns_landed, submission_attempts, control_seconds
FROM round_comparison
WHERE bout LIKE '%Jones%Reyes%' OR bout LIKE '%Yan%Malley%'
   OR bout LIKE '%Gane%Volkov%'
ORDER BY date, fight_id, round_no, side;

-- One row per fighter per fight. Missing round data stays NULL.
SELECT date, event, fighter, result, method, significant_landed,
       submission_attempts, rounds_recorded
FROM fighter_totals WHERE date='1995-12-16'
ORDER BY fight_id, side;

-- Only show fights that have no round breakdown.
SELECT date, bout FROM fighter_totals
WHERE rounds_recorded=0 AND side=1 ORDER BY date;
