-- After successful dbt build, use the release-specific schema JUDGE_<64_hex>.
-- In a read-only client: TSV, lowercase headers, empty fields for SQL NULL.
select fight_id, to_char(date,'YYYY-MM-DD') as date, division, method, round_no, seconds,
       side, fighter_id, result,
       knockdowns, submission_attempts, reversals, control_seconds,
       significant_landed, significant_attempted, total_landed, total_attempted,
       takedowns_landed, takedowns_attempted, head_landed, head_attempted,
       body_landed, body_attempted, leg_landed, leg_attempted, distance_landed,
       distance_attempted, clinch_landed, clinch_attempted, ground_landed, ground_attempted
from fct_java_input
order by date, fight_id, round_no, side;
