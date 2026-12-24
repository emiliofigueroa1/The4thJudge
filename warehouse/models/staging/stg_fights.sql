select payload:"fight_id"::varchar as fight_id,
       payload:"event_id"::varchar as event_id, payload:"event"::varchar as event,
       to_date(payload:"date"::varchar,'YYYY-MM-DD') as date,
       payload:"division"::varchar as division, payload:"method"::varchar as method,
       payload:"end_round"::integer as end_round, payload:"end_time"::varchar as end_time,
       payload:"referee"::varchar as referee, payload:"decision"::integer as decision
from {{ ref('snapshot_rows') }}
where dataset = 'fights'
