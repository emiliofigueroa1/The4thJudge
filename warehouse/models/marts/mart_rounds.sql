select r.fight_id, r.side, r.fighter_id, r.round_no, r.seconds,
       r.knockdowns, r.submission_attempts, r.reversals, r.control_seconds,
       r.significant_landed, r.significant_attempted, r.total_landed, r.total_attempted,
       r.takedowns_landed, r.takedowns_attempted, r.head_landed, r.head_attempted,
       r.body_landed, r.body_attempted, r.leg_landed, r.leg_attempted,
       r.distance_landed, r.distance_attempted, r.clinch_landed, r.clinch_attempted,
       r.ground_landed, r.ground_attempted
from {{ ref('fct_java_input') }} r
join {{ ref('mart_decisions') }} d on d.fight_id = r.fight_id
