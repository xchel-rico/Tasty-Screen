-- One human-annotated bounding box; never mixed with detector predictions.
select md5(i.image_id || ':' || a.ordinality::text) as annotation_id,
       i.image_id, c.food_category_key, a.ordinality as box_number,
       (a.value->>'x')::numeric as x, (a.value->>'y')::numeric as y,
       (a.value->>'width')::numeric as width, (a.value->>'height')::numeric as height
from {{ source('bronze', 'annotated_images') }} i
join {{ ref('dim_annotated_image') }} image on image.image_id = i.image_id
cross join lateral jsonb_array_elements(i.annotations) with ordinality as a(value, ordinality)
join {{ ref('dim_food_category') }} c on c.food_category = a.value->>'label'
