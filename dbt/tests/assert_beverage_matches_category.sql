-- A food is a beverage exactly when its category is a beverage category,
-- so Q7 gives the same answer from dim_food or from dim_food_category.
-- Returns failing rows.
select d.canonical_food_name, d.food_category, d.is_beverage, c.is_beverage as category_is_beverage
from {{ ref('food_dictionary') }} as d
join {{ ref('food_categories') }} as c on c.food_category = d.food_category
where d.is_beverage <> c.is_beverage
