-- Category presence episodes: one per contiguous run of positive timestamps with
-- no gap above 3 seconds. Multiple boxes in the same category/frame count once.
with per_frame as (
    select f.clip_link, f.batch_id, f.model_name, f.model_version, f.frame_time_sec,
           d->>'food_category' as food_category,
           max((d->>'confidence')::numeric) as confidence
    from {{ ref('stg_visual_frames') }} f
    cross join lateral jsonb_array_elements(f.detections) d
    group by 1,2,3,4,5,6
), previous as (
    select *, lag(frame_time_sec) over (
        partition by clip_link, model_version, food_category order by frame_time_sec
    ) as previous_sec from per_frame
)
select clip_link, batch_id, model_name, model_version, food_category,
       count(*) filter (where previous_sec is null or frame_time_sec - previous_sec > 3)::int as occurrence_count,
       round(avg(confidence), 3)::numeric(4,3) as avg_confidence,
       round(max(confidence), 3)::numeric(4,3) as max_confidence,
       floor(min(frame_time_sec))::int as first_seen_sec
from previous
group by 1,2,3,4,5
