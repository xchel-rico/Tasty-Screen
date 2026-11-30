-- dim_food, SCD Type 1: our canonical foods with their detector category and USDA nutrients.
select
    md5(canonical_food_name)   as food_key,
    md5(food_category)         as food_category_key,
    fdc_id                     as source_food_id,
    canonical_food_name,
    food_category,
    meal_type,
    is_beverage,
    energy_kcal_100g,
    protein_g_100g
from {{ ref('stg_foods') }}
