-- Fail instead of silently dropping detector classes absent from the dictionary.
select distinct v.food_category
from {{ ref('stg_visual_refs') }} v
left join {{ ref('food_categories') }} c on c.food_category = v.food_category
where c.food_category is null
