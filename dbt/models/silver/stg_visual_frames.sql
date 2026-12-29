-- Latest complete visual batch for each clip and model version in the selected mode.
with clips as (
    select b.batch_id, b.processed_at, b.silver_output->'model' as model, c.clip
    from {{ source('bronze', 'visual_batches') }} b
    cross join lateral jsonb_array_elements(b.silver_output->'clips') c(clip)
    where b.batch_id like '{{ var("mode") }}\_%'
), ranked as (
    select *, row_number() over (
        partition by clip->>'clip_link', model->>'version'
        order by processed_at desc, batch_id desc
    ) as rn from clips
)
select batch_id, model->>'name' as model_name, model->>'version' as model_version,
       (model->>'confidence_threshold')::numeric(4,3) as confidence_threshold,
       clip->>'clip_link' as clip_link, frame->>'path' as frame_path,
       (frame->>'frame_time_sec')::numeric as frame_time_sec,
       frame->>'image_sha256' as image_sha256,
       (frame->>'width')::int as width, (frame->>'height')::int as height,
       frame->'detections' as detections
from ranked
cross join lateral jsonb_array_elements(clip->'frames') f(frame)
where rn = 1
