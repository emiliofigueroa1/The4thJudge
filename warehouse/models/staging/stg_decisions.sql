select payload:"fight_id"::varchar as fight_id, payload:"method"::varchar as method,
       payload:"winner_side"::integer as winner_side,
       payload:"cards_available"::integer as cards_available
from {{ ref('snapshot_rows') }}
where dataset = 'decisions'
