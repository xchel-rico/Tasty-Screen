-- Detect stale, missing, or outdated text facts after corrections and mode changes.
with expected as (
    select s.scene_key, s.movie_key, f.food_key, d.method_key, t.reference_type,
           t.original_label, t.occurrence_count, t.batch_id
    from {{ ref('stg_text_refs') }} as t
    join {{ ref('dim_scene') }} as s on s.clip_link = t.clip_link
    join {{ ref('dim_food') }} as f on f.canonical_food_name = t.canonical_food_name
    join {{ ref('dim_detection_method') }} as d
      on d.is_current
     and d.method_name = case t.reference_type when 'MENTION' then 'subtitle_match'
                                               else 'description_match' end
),
actual as (
    select scene_key, movie_key, food_key, method_key, reference_type,
           original_label, occurrence_count, batch_id
    from {{ ref('fact_food_reference') }}
    where reference_type in ('MENTION', 'DESCRIBED')
)
select coalesce(e.scene_key, a.scene_key) as scene_key,
       coalesce(e.food_key, a.food_key) as food_key,
       coalesce(e.reference_type, a.reference_type) as reference_type
from expected as e
full outer join actual as a
  on e.scene_key = a.scene_key
 and e.food_key = a.food_key
 and e.method_key = a.method_key
 and e.reference_type = a.reference_type
where e.scene_key is null or a.scene_key is null
   or e.movie_key is distinct from a.movie_key
   or e.original_label is distinct from a.original_label
   or e.occurrence_count is distinct from a.occurrence_count
   or e.batch_id is distinct from a.batch_id
