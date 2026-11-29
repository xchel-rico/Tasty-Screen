-- When a fact knows the exact food, its category must be the category of that food.
-- Returns failing rows.
select r.*
from {{ ref('fact_food_reference') }} as r
join {{ ref('dim_food') }} as f on f.food_key = r.food_key
where r.food_category_key <> f.food_category_key
