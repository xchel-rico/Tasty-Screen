-- Fail instead of silently dropping detector classes absent from the dictionary.
select distinct v.food_category
from {{ ref('stg_visual_refs') }} v
left join {{ ref('food_dictionary') }} d on d.food_category = v.food_category
where d.food_category is null
