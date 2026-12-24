select f.fight_id
from {{ ref('stg_fights') }} f
left join {{ ref('stg_decisions') }} d on d.fight_id = f.fight_id
where f.decision not in (0,1) or f.decision <> case when d.fight_id is null then 0 else 1 end
   or (f.decision = 1 and (f.method <> d.method or d.cards_available not in (0,1)
       or d.winner_side not in (0,1,2) or d.winner_side is null))
union all
select d.fight_id from {{ ref('stg_decisions') }} d
left join {{ ref('stg_fights') }} f on f.fight_id = d.fight_id
where f.fight_id is null
