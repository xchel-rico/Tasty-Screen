-- dim_scene: one row per valid clip, including clips without any food,
-- because they are the denominator of rates such as Q4 (references per 100 scenes).
select
    md5(clip_link)                             as scene_key,
    clip_link,
    clip_title,
    md5(movie_name || '|' || release_year)     as movie_key,
    description_text                           as scene_description,   -- W5: cleaned visual descriptions
    subtitle_text,
    (select count(distinct v.frame_path)::int
     from {{ ref('stg_visual_frames') }} v
     join {{ ref('dim_detection_method') }} d
       on d.method_name = 'visual_rfdetr' and d.is_current and d.model_version = v.model_version || '-presence3s-v1'
     where v.clip_link = s.clip_link)          as n_frames_sampled,
    batch_id
from {{ ref('stg_cinepile_clips') }} s
where reject_reason is null
