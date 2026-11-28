-- fact_food_reference. Grain: one canonical food x scene x evidence type x method version.
--
-- Incremental (W1, W7): each run only processes the batches from the latest one on.
-- Strategy delete+insert with unique_key = batch_id: re-running a batch first deletes
-- all its fact rows and inserts them again, so the load is idempotent and rows that
-- are no longer found disappear. The grain itself is checked by the unique test on
-- food_reference_key (schema.yml).
{{ config(
    materialized='incremental',
    unique_key='batch_id',
    incremental_strategy='delete+insert'
) }}

with refs as (
    select *
    from {{ ref('stg_text_refs') }}
    {% if is_incremental() %}
    where batch_id >= (select coalesce(max(batch_id), '') from {{ this }})
    {% endif %}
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
