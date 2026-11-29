-- Canonical foods (seed food_dictionary) enriched with USDA SR Legacy. Rules F1-F4.
-- F4: energy = nutrient 1008 (KCAL), protein = nutrient 1003 (G), per 100 g;
-- the unit is part of the join, so a wrong id gives NULL and fails the not_null test.

with nutrients as (
    select
        fn.fdc_id,
        max(case when n.id = '1008' and n.unit_name = 'KCAL' then fn.amount::numeric end) as energy_kcal_100g,
        max(case when n.id = '1003' and n.unit_name = 'G'    then fn.amount::numeric end) as protein_g_100g
    from {{ source('bronze', 'usda_food_nutrient') }} as fn
    join {{ source('bronze', 'usda_nutrient') }} as n on n.id = fn.nutrient_id
    where fn.nutrient_id in ('1008', '1003')
    group by fn.fdc_id
)

select
    d.canonical_food_name,
    d.food_category,
    d.meal_type,
    d.is_beverage,
    d.fdc_id,
    u.description                      as usda_description,  -- F3: NULL if fdc_id is unknown
    round(n.energy_kcal_100g, 2)       as energy_kcal_100g,
    round(n.protein_g_100g, 2)         as protein_g_100g
from {{ ref('food_dictionary') }} as d
left join {{ source('bronze', 'usda_food') }} as u on u.fdc_id = d.fdc_id
left join nutrients as n on n.fdc_id = d.fdc_id
