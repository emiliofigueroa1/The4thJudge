-- A fighter's activity record includes finishes. It carries no scoring features.
select p.fighter_id, f.fight_id, f.event_id, f.event, f.date, f.division, f.method,
       p.result, opp.fighter_id as opponent_id, f.end_round, f.end_time
from {{ ref('eligible_fights') }} e
join {{ ref('stg_fights') }} f on f.fight_id = e.fight_id
join {{ ref('stg_participants') }} p on p.fight_id = f.fight_id
join {{ ref('stg_participants') }} opp on opp.fight_id = p.fight_id and opp.side <> p.side
