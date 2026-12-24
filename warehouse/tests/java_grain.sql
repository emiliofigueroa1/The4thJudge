select fight_id, round_no from {{ ref('fct_java_input') }}
group by fight_id, round_no
having count(*) <> 2 or count(distinct fighter_id) <> 2
   or count(distinct side) <> 2 or min(seconds) <= 0 or min(seconds) <> max(seconds)
union all
select 'empty release', 0 from (select count(*) as rows_found from {{ ref('fct_java_input') }}) t
where rows_found = 0
