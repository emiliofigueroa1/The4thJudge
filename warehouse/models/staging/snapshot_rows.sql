-- Each branch can see exactly one object. A rebuild replaces, never appends.
with documents as (
  {% for name, binding in manifest_tables().items() %}
  select '{{ name }}' as dataset, payload from (
    {{ read_object(binding[0], name ~ '.jsonl.gz') }}
  ) s
  {% if not loop.last %}union all{% endif %}
  {% endfor %}
)
select dataset, payload
from documents
where (select count(*) from {{ ref('release_manifest') }}) = 1
