-- This single object is published last, after all six compressed inputs.
select payload
from (
  {{ read_object('FIGHT_ARCHIVE', 'manifest.json') }}
) m
where payload:"release_id"::varchar = '{{ release_id() }}'
