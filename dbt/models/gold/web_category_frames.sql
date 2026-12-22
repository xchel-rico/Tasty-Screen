-- Serving model for the website: one row per detection of the current visual
-- method, with everything the publish_site task needs to write the JSON files
-- (examples/website/README.md). Boxes go from pixels to fractions of the image
-- (0-1, top-left corner). Only frames with at least one detection appear here.
select
    d.detection_id,
    f.frame_id,
    replace(c.food_category, ' ', '-')            as category_slug,
    c.food_category                               as category_name,
    c.is_beverage,
    mv.movie_title                                as movie,
    mv.release_year                               as year,
    s.clip_link,
    f.timestamp_sec,
    f.image_path,
    f.image_sha256,
    -- key in the website bucket, named by content so the same image is never uploaded twice
    'frames/' || f.image_sha256 || '.jpg'         as image_key,
    f.width,
    f.height,
    round(d.confidence, 3)                        as confidence,
    round(d.x / f.width, 4)                       as box_x,
    round(d.y / f.height, 4)                      as box_y,
    round(d.w / f.width, 4)                       as box_width,
    round(d.h / f.height, 4)                      as box_height,
    m.model_version
from {{ ref('frame_detection') }} d
join {{ ref('frame') }} f on f.frame_id = d.frame_id
join {{ ref('dim_scene') }} s on s.scene_key = f.scene_key
join {{ ref('dim_movie') }} mv on mv.movie_key = s.movie_key
join {{ ref('dim_food_category') }} c on c.food_category_key = d.food_category_key
join {{ ref('dim_detection_method') }} m on m.method_key = d.method_key and m.is_current
