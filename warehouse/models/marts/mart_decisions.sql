select d.fight_id, f.event_id, f.event, f.date, f.division, f.method,
       f.end_round, f.end_time, f.referee, d.winner_side, d.cards_available,
       a.fighter_id as first_id, b.fighter_id as second_id
from {{ ref('eligible_fights') }} e
join {{ ref('stg_fights') }} f on f.fight_id = e.fight_id
join {{ ref('stg_decisions') }} d on d.fight_id = f.fight_id
join {{ ref('stg_participants') }} a on a.fight_id = f.fight_id and a.side = 1
join {{ ref('stg_participants') }} b on b.fight_id = f.fight_id and b.side = 2
where f.decision = 1
