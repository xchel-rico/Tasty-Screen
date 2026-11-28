-- Aliases are inserted into a regular expression, so they may only contain
-- lower-case letters and single spaces. Returns failing rows.
select * from {{ ref('food_aliases') }}
where alias !~ '^[a-z]+( [a-z]+)*$'
