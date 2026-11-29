-- One row per CinePile clip, cleaned. Rules C1-C7 (docs/data_quality_rules.md).
-- Clips that fail a rule stay here with a reject_reason; downstream models keep
-- only reject_reason IS NULL, and rejected_clips lists the others.

with source_rows as (
    select *
    from {{ source('bronze', 'cinepile_rows') }}
    where batch_id like '{{ var("mode") }}\_%'
),

-- C1 one row per clip; C2 all rows of a clip must agree on the clip fields.
clip_checks as (
    select
        yt_clip_link,
        max(batch_id) as batch_id,
        count(*)      as n_source_rows,
        greatest(
            count(distinct coalesce(yt_clip_title, '<null>')),
            count(distinct coalesce(movie_name, '<null>')),
            count(distinct coalesce(year, -999)),
            count(distinct coalesce(genre::text, '<null>')),
            count(distinct coalesce(movie_scene, '<null>')),
            count(distinct coalesce(subtitles, '<null>'))
        ) > 1 as is_inconsistent
    from source_rows
    group by yt_clip_link
),

first_row as (
    select distinct on (yt_clip_link) *
    from source_rows
    order by yt_clip_link, source_file, source_row
),

parsed as (
    select
        f.yt_clip_link                                              as clip_link,
        f.yt_clip_title                                             as clip_title,
        nullif(trim(f.movie_name), '')                              as cinepile_name,  -- C7: always text
        f.year                                                      as cinepile_year,
        -- C4: Movieclips titles read "Title (YYYY) - Scene ..."
        substring(f.yt_clip_title from '^(.+?) \(\d{4}\)')          as title_name,
        substring(f.yt_clip_title from '^.+? \((\d{4})\)')::int     as title_year,
        f.genre[1]                                                  as genre,          -- C5
        f.movie_scene                                               as scene_text,
        -- C6: DESCRIBED text = only the <visual descriptions> lines, without the tag
        (select string_agg(line, E'\n' order by n)
         from (select regexp_replace(substr(l, length('<visual descriptions>') + 1),
                                     '^\s*(Description:)?\s*', '') as line, n
               from unnest(string_to_array(f.movie_scene, E'\n')) with ordinality as t(l, n)
               where l like '<visual descriptions>%') as d
         where line <> '')                                          as description_text,
        -- MENTION text = the subtitles, without the <subtitle> tags
        (select string_agg(line, E'\n' order by n)
         from (select trim(regexp_replace(l, '^<subtitle>', '')) as line, n
               from unnest(string_to_array(f.subtitles, E'\n')) with ordinality as t(l, n)) as s
         where line <> '')                                          as subtitle_text,
        c.batch_id,
        c.n_source_rows,
        c.is_inconsistent
    from first_row as f
    join clip_checks as c using (yt_clip_link)
),

resolved as (
    select
        *,
        coalesce(cinepile_name, title_name) as movie_name,
        case when cinepile_name is not null then 'cinepile'
             when title_name is not null then 'clip_title' end as movie_name_source,
        case when cinepile_year between 1900 and 2100 then cinepile_year
             when title_year between 1900 and 2100 then title_year end as release_year,
        case when cinepile_year between 1900 and 2100 then 'cinepile'
             when title_year between 1900 and 2100 then 'clip_title' end as year_source
    from parsed
)

select
    clip_link,
    clip_title,
    movie_name,
    movie_name_source,
    release_year::smallint as release_year,
    year_source,
    genre,
    subtitle_text,
    description_text,
    scene_text,
    n_source_rows,
    batch_id,
    case
        when is_inconsistent                       then 'inconsistent_clip_rows'  -- C2
        when clip_link !~ 'v=[A-Za-z0-9_-]{11}'    then 'bad_clip_link'           -- C3
        when movie_name is null                    then 'missing_movie_name'      -- C4
        when release_year is null                  then 'year_out_of_range'       -- C4
    end as reject_reason
from resolved
