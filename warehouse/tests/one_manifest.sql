select count(*) as found
from {{ ref('release_manifest') }}
having count(*) <> 1
