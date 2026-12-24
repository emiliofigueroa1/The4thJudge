with scorecards as (
  select d.fight_id, d.cards_available, f.end_round, j.judge,
         count(j.round_no) as num_rows, count(distinct j.round_no) as num_rounds,
         min(j.round_no) as first_round, max(j.round_no) as last_round,
         count(j.first) as first_scores, count(j.second) as second_scores
  from {{ ref('stg_decisions') }} d
  join {{ ref('stg_fights') }} f on d.fight_id = f.fight_id
  left join {{ ref('stg_judge_rounds') }} j on j.fight_id = d.fight_id
  group by d.fight_id, d.cards_available, f.end_round, j.judge
)
select fight_id from scorecards
group by fight_id, cards_available
having (cards_available = 1 and
  (count(judge) <> 3 or min(case when num_rows = end_round and num_rounds = end_round
   and first_round = 1 and last_round = end_round and first_scores = end_round
   and second_scores = end_round then 1 else 0 end) <> 1))
  or (cards_available = 0 and count(judge) > 0)
union all
select j.fight_id from {{ ref('stg_judge_rounds') }} j
left join {{ ref('stg_decisions') }} d on d.fight_id = j.fight_id
where d.fight_id is null
