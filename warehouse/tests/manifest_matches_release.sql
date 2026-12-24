with actual as (
  select dataset, count(*) as observed
  from {{ ref('snapshot_rows') }}
  group by dataset
), expected as (
  {% for name, binding in manifest_tables().items() %}
  select '{{ name }}' as dataset, '{{ binding[1] }}' as bucket,
         'v1/releases/{{ release_id() }}/{{ name }}.jsonl.gz' as object_key,
         payload:"tables"."{{ name }}" as spec
  from {{ ref('release_manifest') }}
  {% if not loop.last %}union all{% endif %}
  {% endfor %}
)
select e.dataset, a.observed
from expected e
left join actual a using (dataset)
where coalesce(e.spec:"bucket"::varchar,'') <> e.bucket
   or coalesce(e.spec:"key"::varchar,'') <> e.object_key
   or not regexp_like(coalesce(e.spec:"sha256"::varchar,''), '[a-f0-9]{64}')
   or coalesce(e.spec:"rows"::integer,-1) <> coalesce(a.observed,0)
   or (e.dataset <> 'judge_rounds' and coalesce(a.observed,0) = 0)
