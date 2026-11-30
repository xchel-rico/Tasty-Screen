-- Grain: one food or visual category x scene x evidence type x method version.
--
-- Rebuild from the selected mode's complete silver input on every run. This also
-- removes facts from corrected or emptied batches and supports mode changes.
{{ config(materialized='table') }}
with text_facts as (
    select md5(f.food_key || '|' || s.scene_key || '|' || r.reference_type || '|' || d.method_key) as food_reference_key,
           s.movie_key, s.scene_key, f.food_key, f.food_category_key, d.method_key, r.reference_type,
           r.original_label, r.occurrence_count, 1.000::numeric(4,3) as avg_confidence,
           1.000::numeric(4,3) as max_confidence, null::int as first_seen_sec, r.batch_id
    from {{ ref('stg_text_refs') }} r
    join {{ ref('dim_scene') }} s on s.clip_link = r.clip_link
    join {{ ref('dim_food') }} f on f.canonical_food_name = r.canonical_food_name
    join {{ ref('dim_detection_method') }} d on d.is_current
      and d.method_name = case r.reference_type when 'MENTION' then 'subtitle_match' else 'description_match' end
), visual_facts as (
    select md5(c.food_category_key || '|' || s.scene_key || '|VISUAL|' || d.method_key) as food_reference_key,
           s.movie_key, s.scene_key, null::text as food_key, c.food_category_key, d.method_key, 'VISUAL'::text as reference_type,
           r.food_category as original_label, r.occurrence_count, r.avg_confidence,
           r.max_confidence, r.first_seen_sec, r.batch_id
    from {{ ref('stg_visual_refs') }} r
    join {{ ref('dim_scene') }} s on s.clip_link = r.clip_link
    join {{ ref('dim_food_category') }} c on c.food_category = r.food_category
    join {{ ref('dim_detection_method') }} d on d.method_name = 'visual_rfdetr' and d.model_version = r.model_version || '-presence3s-v1'
)
select * from text_facts union all select * from visual_facts
