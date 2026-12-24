select payload:"fighter_id"::varchar as fighter_id,
       payload:"name"::varchar as name, payload:"nickname"::varchar as nickname,
       payload:"dob"::varchar as dob, payload:"height"::varchar as height,
       payload:"reach"::varchar as reach, payload:"stance"::varchar as stance
from {{ ref('snapshot_rows') }}
where dataset = 'fighters'
