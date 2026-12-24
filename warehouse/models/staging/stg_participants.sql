select payload:"fight_id"::varchar as fight_id, payload:"side"::integer as side,
       case when is_null_value(payload:"fighter_id") then null
            else nullif(trim(payload:"fighter_id"::varchar),'') end as fighter_id,
       payload:"result"::varchar as result
from {{ ref('snapshot_rows') }}
where dataset = 'participants'
