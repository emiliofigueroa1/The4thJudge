-- Nullable fighter identifiers are kept in staging and filtered by eligible_fights.
select p.fight_id, 'participants' as issue
from {{ ref('stg_participants') }} p
left join {{ ref('stg_fights') }} f on f.fight_id = p.fight_id
group by p.fight_id
having count(f.fight_id) <> 2 or count(*) <> 2 or count(p.side) <> 2
    or min(p.side) <> 1 or max(p.side) <> 2
union all
select f.fight_id, 'missing participants'
from {{ ref('stg_fights') }} f
left join {{ ref('stg_participants') }} p on p.fight_id = f.fight_id
where p.fight_id is null
union all
select r.fight_id, 'round key'
from {{ ref('stg_rounds') }} r
left join {{ ref('stg_participants') }} p on p.fight_id = r.fight_id and p.side = r.side
group by r.fight_id, r.round_no, r.side
having count(*) <> 1 or count(p.side) <> 1 or count(r.round_no) <> 1
    or min(r.round_no) < 1 or min(r.audit_status) not in ('matched','legacy','flagged','unaudited')
