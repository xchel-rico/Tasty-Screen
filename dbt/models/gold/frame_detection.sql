-- One row per detector bounding box in a frame and model version.
select
    md5(jsonb_build_array(f.frame_id, m.method_key, detection.ordinality)::text) as detection_id,
    f.frame_id,
    c.food_category_key,
    m.method_key,
    (detection.value->>'confidence')::numeric as confidence,
    (detection.value->'bbox_xyxy'->>0)::numeric as x,
    (detection.value->'bbox_xyxy'->>1)::numeric as y,
    (detection.value->'bbox_xyxy'->>2)::numeric - (detection.value->'bbox_xyxy'->>0)::numeric as w,
    (detection.value->'bbox_xyxy'->>3)::numeric - (detection.value->'bbox_xyxy'->>1)::numeric as h,
    v.batch_id
from {{ ref('stg_visual_frames') }} v
join {{ ref('dim_scene') }} s on s.clip_link = v.clip_link
join {{ ref('frame') }} f on f.scene_key = s.scene_key
    and f.image_path = v.frame_path and f.timestamp_sec = v.frame_time_sec
    and f.image_sha256 = v.image_sha256
join {{ ref('dim_detection_method') }} m on m.method_name = 'visual_rfdetr'
    and m.model_version = v.model_version || '-presence3s-v1'
cross join lateral jsonb_array_elements(v.detections) with ordinality as detection(value, ordinality)
join {{ ref('dim_food_category') }} c on c.food_category = detection.value->>'food_category'
