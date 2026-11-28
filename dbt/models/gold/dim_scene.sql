-- dim_scene: one row per valid clip, including clips without any food,
-- because they are the denominator of rates such as Q4 (references per 100 scenes).
select
    md5(clip_link)                             as scene_key,
    clip_link,
    clip_title,
    md5(movie_name || '|' || release_year)     as movie_key,
    description_text                           as scene_description,   -- W5: cleaned visual descriptions
    subtitle_text,
    null::int                                  as n_frames_sampled,    -- filled by the visual path (A6)
    batch_id
from {{ ref('stg_cinepile_clips') }}
where reject_reason is null
