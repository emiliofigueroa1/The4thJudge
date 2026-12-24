-- Complete historical performance. Judge cards never flow into this projection.
select f.fight_id, f.date, f.division, f.method, r.round_no, r.seconds,
       p.side, p.fighter_id, p.result,
       r.knockdowns, r.submission_attempts, r.reversals, r.control_seconds,
       r.significant_landed, r.significant_attempted,
       r.total_landed, r.total_attempted, r.takedowns_landed, r.takedowns_attempted,
       r.head_landed, r.head_attempted, r.body_landed, r.body_attempted,
       r.leg_landed, r.leg_attempted, r.distance_landed, r.distance_attempted,
       r.clinch_landed, r.clinch_attempted, r.ground_landed, r.ground_attempted
from {{ ref('eligible_fights') }} e
join {{ ref('stg_fights') }} f on f.fight_id = e.fight_id
join {{ ref('stg_participants') }} p on p.fight_id = f.fight_id
join {{ ref('stg_rounds') }} r on r.fight_id = p.fight_id and r.side = p.side
