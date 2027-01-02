-- All imported boxes must reach the fact table and remain inside their images.
with expected as (
    select coalesce(sum(jsonb_array_length(annotations)), 0) as n
    from {{ source('bronze', 'annotated_images') }}
), actual as (
    select count(*) as n from {{ ref('fact_food_annotation') }}
)
select 'missing annotations' as problem from expected, actual where expected.n <> actual.n
union all
select 'invalid box' from {{ ref('fact_food_annotation') }}
where x - width / 2 < -0.00000001 or y - height / 2 < -0.00000001
   or x + width / 2 > 1.00000001 or y + height / 2 > 1.00000001
   or width <= 0 or height <= 0
