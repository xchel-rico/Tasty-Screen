-- dim_food_category, SCD Type 1: the 11 detector classes.
select
    md5(food_category)   as food_category_key,
    food_category,
    is_beverage
from {{ ref('food_categories') }}
