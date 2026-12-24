-- Run with sqlite3 -readonly runtime/stats/landed.sqlite < docs/round_curve_audit.sql
.headers on
.mode column
-- One fighter in one complete round is one observation. Keep zero takedowns.
SELECT takedowns_landed AS landed, count(*) AS fighter_rounds,
       sum(count(*)) OVER (ORDER BY takedowns_landed DESC) AS at_least_this_many
FROM fighter_rounds
WHERE eligible=1 AND seconds=300 AND takedowns_landed IS NOT NULL
GROUP BY takedowns_landed ORDER BY landed;

-- The 90% references use only pre-2024 positive observations. All methods qualify.
WITH sample AS (
  SELECT * FROM fighter_rounds WHERE eligible=1 AND seconds=300 AND date<'2024-01-01'
), observations(factor,x) AS (
  SELECT 'significant_landed',significant_landed FROM sample
  UNION ALL SELECT 'other_landed',total_landed-significant_landed FROM sample
  UNION ALL SELECT 'knockdowns',knockdowns FROM sample
  UNION ALL SELECT 'takedowns_landed',takedowns_landed FROM sample
  UNION ALL SELECT 'control_seconds',control_seconds FROM sample
  UNION ALL SELECT 'reversals',reversals FROM sample
), ordered AS (
  SELECT factor,x,row_number() OVER(PARTITION BY factor ORDER BY x) AS rn,
         count(*) OVER(PARTITION BY factor) AS n
  FROM observations WHERE x>0
)
SELECT factor,n AS positive_rounds,x AS reference_90_per_5min
FROM ordered WHERE rn=(999*n+999)/1000 ORDER BY factor;
