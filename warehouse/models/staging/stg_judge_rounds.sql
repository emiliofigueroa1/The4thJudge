select payload:"fight_id"::varchar as fight_id, payload:"judge"::varchar as judge,
       payload:"round_no"::integer as round_no, payload:"first"::integer as first,
       payload:"second"::integer as second, payload:"source"::varchar as source
from {{ ref('snapshot_rows') }}
where dataset = 'judge_rounds'
