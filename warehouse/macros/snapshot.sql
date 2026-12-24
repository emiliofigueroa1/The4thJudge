{% macro release_id() -%}
  {%- set rid = env_var('JUDGE_RELEASE_ID') -%}
  {%- if not modules.re.fullmatch('[a-f0-9]{64}', rid) -%}
    {{ exceptions.raise_compiler_error('JUDGE_RELEASE_ID must be 64 lowercase hexadecimal characters') }}
  {%- endif -%}
  {%- if target.schema | lower != 'judge_' ~ rid -%}
    {{ exceptions.raise_compiler_error('Expected a release-specific target schema. See profiles.yml.example') }}
  {%- endif -%}
  {{ return(rid) }}
{%- endmacro %}

{% macro manifest_tables() %}
  {{ return({
    'fighters':     ['FIGHT_ARCHIVE',    'all-fights'],
    'fights':       ['FIGHT_ARCHIVE',    'all-fights'],
    'participants': ['FIGHT_ARCHIVE',    'all-fights'],
    'decisions':    ['DECISION_ARCHIVE', 'decisions'],
    'judge_rounds': ['DECISION_ARCHIVE', 'decisions'],
    'rounds':       ['ROUND_ARCHIVE',    'round-evidence']
  }) }}
{% endmacro %}

{% macro read_object(stage, filename) %}
  {%- set key = 'v1/releases/' ~ release_id() ~ '/' ~ filename -%}
  select t.$1 as payload
  from @JUDGE_LANDING.{{ stage }}/{{ key }} t
  where metadata$filename = '{{ key }}'
{% endmacro %}
