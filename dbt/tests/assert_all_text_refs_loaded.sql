-- W4 integration check: every text reference found in silver reached the fact table.
-- A missing row means a scene, food or current method failed to join. Returns failing rows.
select t.*
from {{ ref('stg_text_refs') }} as t
where not exists (
    select 1
    from {{ ref('fact_food_reference') }} as r
    join {{ ref('dim_scene') }} as s on s.scene_key = r.scene_key
    join {{ ref('dim_food') }}  as f on f.food_key = r.food_key
    where s.clip_link = t.clip_link
      and f.canonical_food_name = t.canonical_food_name
      and r.reference_type = t.reference_type
)
