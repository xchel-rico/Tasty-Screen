-- dim_movie, SCD Type 1 (rebuilt each run). Natural key: (movie name, release year), W8.
-- Surrogate keys are md5 hashes of the natural key, so they stay the same between
-- runs and the incremental fact table keeps pointing at the right rows.
select
    md5(movie_name || '|' || release_year)     as movie_key,
    movie_name                                 as source_movie_name,
    movie_name                                 as movie_title,     -- W6: trimmed name
    release_year,
    (release_year / 10 * 10)::text || 's'      as decade,
    min(genre)                                 as genre            -- W6: first non-null, alphabetical
from {{ ref('stg_cinepile_clips') }}
where reject_reason is null
group by movie_name, release_year
