-- Every fact row stands for at least one occurrence. Returns failing rows.
select * from {{ ref('fact_food_reference') }}
where occurrence_count < 1
