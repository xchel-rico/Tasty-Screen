-- fact_food_reference. Grain: one food x scene x evidence type x method version.
--
-- Rebuild from the selected mode's complete silver input on every run. This also
-- removes facts from corrected or emptied batches and supports mode changes. Visual
-- facts must eventually be added to this model, not inserted directly into gold.
{{ config(materialized='table') }}

with refs as (
    select *
    from {{ ref('stg_text_refs') }}
),

text_methods as (
    select *
    from {{ ref('dim_detection_method') }}
    where is_current and method_name in ('subtitle_match', 'description_match')
)

select
    md5(f.food_key || '|' || s.scene_key || '|' || r.reference_type || '|' || d.method_key)
                                   as food_reference_key,
    s.movie_key,
    s.scene_key,
    f.food_key,
    f.food_category_key,
    d.method_key,
    r.reference_type,
    r.original_label,
    r.occurrence_count,
    1.000::numeric(4,3)            as avg_confidence,   -- W3: a dictionary hit is exact
    1.000::numeric(4,3)            as max_confidence,
    null::int                      as first_seen_sec,   -- visual evidence only
    r.batch_id
from refs as r
join {{ ref('dim_scene') }} as s on s.clip_link = r.clip_link
join {{ ref('dim_food') }}  as f on f.canonical_food_name = r.canonical_food_name
join text_methods as d
  on d.method_name = case r.reference_type when 'MENTION' then 'subtitle_match'
                                           else 'description_match' end
