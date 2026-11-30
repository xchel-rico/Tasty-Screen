-- No accepted frame or individual detection may disappear when building gold.
with expected_frames as (
    select distinct s.scene_key, v.frame_path, v.frame_time_sec, v.image_sha256
    from {{ ref('stg_visual_frames') }} v
    join {{ ref('dim_scene') }} s on s.clip_link = v.clip_link
), expected_detections as (
    select count(*) as n
    from {{ ref('stg_visual_frames') }} v
    join {{ ref('dim_scene') }} s on s.clip_link = v.clip_link
    cross join lateral jsonb_array_elements(v.detections) d
), actual as (
    select (select count(*) from {{ ref('frame') }}) as frames,
           (select count(*) from {{ ref('frame_detection') }}) as detections
)
select * from actual
where frames <> (select count(*) from expected_frames)
   or detections <> (select n from expected_detections)
