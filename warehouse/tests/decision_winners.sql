select d.fight_id
from {{ ref('stg_decisions') }} d
join {{ ref('stg_participants') }} p on p.fight_id = d.fight_id
group by d.fight_id, d.winner_side
having d.winner_side <> max(case when p.result = 'W' then p.side else 0 end)
    or sum(case when p.result = 'W' then 1 else 0 end) > 1
