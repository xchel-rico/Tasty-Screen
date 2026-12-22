-- One physical frame per scene, path, timestamp and image checksum, including
-- frames with no detections. A frame can be processed by multiple models.
select distinct
    md5(jsonb_build_array(s.scene_key, v.frame_path, v.frame_time_sec, v.image_sha256)::text) as frame_id,
    s.scene_key,
    v.frame_time_sec as timestamp_sec,
    v.frame_path as image_path,
    v.image_sha256,
    v.width,
    v.height
from {{ ref('stg_visual_frames') }} v
join {{ ref('dim_scene') }} s on s.clip_link = v.clip_link
