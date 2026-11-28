-- Exclusion phrases also go into a regular expression. Returns failing rows.
select * from {{ ref('food_exclusions') }}
where phrase !~ '^[a-z]+( [a-z]+)*$'
