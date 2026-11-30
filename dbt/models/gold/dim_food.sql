-- Specific canonical foods and separate category-level detector predictions.
select md5(canonical_food_name) as food_key, fdc_id as source_food_id,
       canonical_food_name, food_category, meal_type, is_beverage,
       energy_kcal_100g, protein_g_100g
from {{ ref('stg_foods') }}
union all
select md5('Visual category: ' || food_category), null::text,
       'Visual category: ' || food_category, food_category, null::text,
       bool_or(is_beverage), null::numeric, null::numeric
from {{ ref('stg_foods') }}
group by food_category
