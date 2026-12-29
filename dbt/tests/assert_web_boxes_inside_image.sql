-- Website boxes are fractions of the image: each one must start inside the
-- image and end at its edge at most. Returns failing rows.
select * from {{ ref('web_category_frames') }}
where box_x < 0 or box_y < 0 or box_width <= 0 or box_height <= 0
   or box_x + box_width > 1.0001 or box_y + box_height > 1.0001
