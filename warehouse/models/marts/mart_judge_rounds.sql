select d.fight_id, j.round_no, j.judge, j.first, j.second, j.source
from {{ ref('mart_decisions') }} d
join {{ ref('stg_judge_rounds') }} j on j.fight_id = d.fight_id
where d.cards_available = 1
