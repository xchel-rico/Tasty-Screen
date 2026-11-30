-- Every accepted visual reference must resolve to a category and a matching fact.
-- Visual categories cannot identify a specific USDA food.
with expected as (
    select s.scene_key, c.food_category_key, d.method_key, r.food_category,
           r.occurrence_count, r.avg_confidence, r.max_confidence, r.first_seen_sec, r.batch_id
    from {{ ref('stg_visual_refs') }} r
    join {{ ref('dim_scene') }} s on s.clip_link = r.clip_link
    left join {{ ref('dim_food_category') }} c on c.food_category = r.food_category
    join {{ ref('dim_detection_method') }} d on d.method_name = 'visual_rfdetr'
      and d.model_version = r.model_version || '-presence3s-v1'
), actual as (
    select * from {{ ref('fact_food_reference') }} where reference_type = 'VISUAL'
)
select coalesce(e.scene_key, a.scene_key) as scene_key,
       coalesce(e.food_category_key, a.food_category_key) as food_category_key
from expected e
full join actual a on a.scene_key = e.scene_key
    and a.food_category_key = e.food_category_key and a.method_key = e.method_key
where e.food_category_key is null or a.food_reference_key is null or e.scene_key is null
   or a.food_key is not null or a.original_label is distinct from e.food_category
   or a.occurrence_count is distinct from e.occurrence_count
   or a.avg_confidence is distinct from e.avg_confidence
   or a.max_confidence is distinct from e.max_confidence
   or a.first_seen_sec is distinct from e.first_seen_sec
   or a.batch_id is distinct from e.batch_id
