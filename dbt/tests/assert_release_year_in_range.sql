-- C4: same range as the CHECK on release_year in the Project 1 DDL. Returns failing rows.
select * from {{ ref('dim_movie') }}
where release_year not between 1900 and 2100
