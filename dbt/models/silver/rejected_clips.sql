{{ config(materialized='view') }}
-- Clips refused by the cleaning rules, with the reason. Nothing is dropped silently.
select clip_link, clip_title, batch_id, reject_reason
from {{ ref('stg_cinepile_clips') }}
where reject_reason is not null
