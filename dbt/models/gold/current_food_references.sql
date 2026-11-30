{{ config(materialized='view') }}
-- Serving view: fact rows of the current method versions, with food, category and method names.
select
    r.*,
    f.canonical_food_name,
    c.food_category,
    c.is_beverage,
    d.method_name,
    d.model_version
from {{ ref('fact_food_reference') }} as r
join {{ ref('dim_food_category') }} as c on c.food_category_key = r.food_category_key
left join {{ ref('dim_food') }} as f on f.food_key = r.food_key
join {{ ref('dim_detection_method') }} as d on d.method_key = r.method_key
where d.is_current
