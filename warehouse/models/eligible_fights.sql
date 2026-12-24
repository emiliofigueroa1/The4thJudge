-- Fail the entire bout if one side or any expected round fails.
with participants_ok as (
    select fight_id from {{ ref('stg_participants') }}
    group by fight_id
    having count(*) = 2 and min(side) = 1 and max(side) = 2
       and count(distinct nullif(trim(fighter_id), '')) = 2
), round_pair as (
    select r.fight_id, r.round_no,
           case when count(*) = 2 and min(r.side) = 1 and max(r.side) = 2
                 and count(r.seconds) = 2 and min(r.seconds) > 0
                 and min(r.seconds) = max(r.seconds)
                 and min(case when r.audit_status = 'matched'
                             or (r.audit_status = 'legacy' and f.date < '2010-01-01')
                              then 1 else 0 end) = 1
                then 1 else 0 end as valid
    from {{ ref('stg_rounds') }} r
    join {{ ref('stg_fights') }} f on f.fight_id = r.fight_id
    group by r.fight_id, r.round_no
)
select f.fight_id
from {{ ref('stg_fights') }} f
join participants_ok p on p.fight_id = f.fight_id
join round_pair r on r.fight_id = f.fight_id
group by f.fight_id, f.end_round
having min(r.valid) = 1 and count(*) = f.end_round
   and count(r.round_no) = f.end_round and min(r.round_no) = 1 and max(r.round_no) = f.end_round
