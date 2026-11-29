-- Food found in text, aggregated to the fact grain. Rules T1-T5.
-- One regular expression with every alias (longest first) is applied to each text,
-- after removing the exclusion phrases.

with clips as (
    select clip_link, batch_id, subtitle_text, description_text
    from {{ ref('stg_cinepile_clips') }}
    where reject_reason is null
),

aliases as (
    select lower(alias) as alias, canonical_food_name
    from {{ ref('food_aliases') }}
),

patterns as (
    select
        -- T3: whole words (\m...\M), case-insensitive, longest alias first
        (select '\m(' || string_agg(alias, '|' order by length(alias) desc, alias) || ')\M'
         from aliases) as alias_re,
        -- T2: phrases that contain an alias but are not food
        (select '\m(' || string_agg(lower(phrase), '|' order by length(phrase) desc, phrase) || ')\M'
         from {{ ref('food_exclusions') }}) as exclusion_re
),

-- T1: MENTION only from subtitles, DESCRIBED only from visual descriptions
texts as (
    select clip_link, batch_id, 'MENTION' as reference_type, subtitle_text as body from clips
    union all
    select clip_link, batch_id, 'DESCRIBED', description_text from clips
),

matches as (
    select t.clip_link, t.batch_id, t.reference_type, lower(m[1]) as label
    from texts as t
    cross join patterns as p
    cross join lateral regexp_matches(
        regexp_replace(coalesce(t.body, ''), p.exclusion_re, ' ', 'gi'),
        p.alias_re, 'gi') as m
)

-- T4: one row per (clip, food, type); T5: the alias written most often
select
    m.batch_id,
    m.clip_link,
    a.canonical_food_name,
    m.reference_type,
    left(mode() within group (order by m.label), 100) as original_label,
    count(*)::int                                     as occurrence_count
from matches as m
join aliases as a on a.alias = m.label
group by m.batch_id, m.clip_link, a.canonical_food_name, m.reference_type
