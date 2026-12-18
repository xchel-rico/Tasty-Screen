"""Compute the answers to the seven business questions (Q1-Q7) for the website.

Replicates the dbt logic on the local sample data, because the warehouse is not
reachable from the website:

- silver: stg_cinepile_clips cleaning rules (clip fields, movie name/year
  fallbacks, primary genre) and stg_text_refs alias matching with exclusions.
- gold: fact_food_reference aggregations behind sql/03_business_queries.sql.
- VISUAL facts come from examples/website/categories/*.json, the same sample
  frames the website sample uses (real clip links, made-up boxes).

Writes website/app/data/research.json, which the /research page imports.

Run from the repository root:

    python scripts/build_website_research.py
"""
import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
SEEDS = ROOT / 'dbt/seeds'
CLIPS_PARQUET = ROOT / 'sample_data/cinepile/cinepile_sample.parquet'
WEBSITE_FRAMES = ROOT / 'examples/website/categories'
OUT = ROOT / 'website/app/data/research.json'

CLIP_LINK_RE = re.compile(r'[?&]v=[A-Za-z0-9_-]{11}')
TITLE_RE = re.compile(r'^(.+?) \((\d{4})\)')
WORD_LEFT = r'(?<!\w)'
WORD_RIGHT = r'(?!\w)'


def read_csv(name):
    with (SEEDS / name).open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def clean_lines(text, prefix):
    """Lines of `text` that start with `prefix`, tag and 'Description:' removed."""
    if not text:
        return ''
    lines = []
    for line in str(text).split('\n'):
        if not line.startswith(prefix):
            continue
        body = line[len(prefix):]
        body = re.sub(r'^\s*(Description:)?\s*', '', body)
        body = body.strip()
        if body:
            lines.append(body)
    return '\n'.join(lines)


def load_clips():
    """One row per valid clip, mirroring stg_cinepile_clips reject rules C3-C4."""
    seen = {}
    for row in pq.read_table(CLIPS_PARQUET).to_pylist():
        link = row.get('yt_clip_link')
        if not link or link in seen:
            continue
        title = row.get('yt_clip_title') or ''
        movie_name = (row.get('movie_name') or '').strip() or None
        year = row.get('year')
        try:
            year = int(year)
        except (TypeError, ValueError):
            year = None
        title_name, title_year = None, None
        match = TITLE_RE.match(title)
        if match:
            title_name, title_year = match.group(1), int(match.group(2))
        movie_name = movie_name or title_name
        release_year = year if year and 1900 <= year <= 2100 else (
            title_year if title_year and 1900 <= title_year <= 2100 else None)
        if not CLIP_LINK_RE.search(link) or not movie_name or release_year is None:
            continue
        genre = row.get('genre')
        if isinstance(genre, (list, tuple)):
            genre = genre[0] if genre else None
        seen[link] = {
            'clip_link': link,
            'clip_title': title or None,
            'movie_name': movie_name,
            'release_year': release_year,
            'genre': genre or None,
            'subtitle_text': clean_lines(row.get('subtitles'), '<subtitle>'),
            'description_text': clean_lines(row.get('movie_scene'), '<visual descriptions>'),
        }
    return list(seen.values())


def slugify(name):
    return name.strip().lower().replace(' ', '-')


def load_seeds():
    aliases = {}
    for row in read_csv('food_aliases.csv'):
        aliases[row['alias'].strip().lower()] = row['canonical_food_name'].strip()
    dictionary = {}
    for row in read_csv('food_dictionary.csv'):
        dictionary[row['canonical_food_name'].strip()] = {
            'category': slugify(row['food_category']),
            'is_beverage': row['is_beverage'].strip().lower() == 'true',
        }
    categories = {slugify(row['food_category']): row['is_beverage'].strip().lower() == 'true'
                  for row in read_csv('food_categories.csv')}
    exclusions = sorted((row['phrase'].strip().lower() for row in read_csv('food_exclusions.csv')),
                        key=len, reverse=True)
    return aliases, dictionary, categories, exclusions


def build_patterns(aliases, exclusions):
    def pattern(terms):
        body = '|'.join(re.escape(term) for term in terms)
        return re.compile(WORD_LEFT + '(' + body + ')' + WORD_RIGHT, re.IGNORECASE)

    # T2 exclusions blank out non-food phrases before matching, like the dbt model.
    exclusion_re = pattern(exclusions) if exclusions else None
    alias_terms = sorted(aliases, key=lambda a: (-len(a), a))
    alias_re = pattern(alias_terms)
    return exclusion_re, alias_re, aliases


def text_facts(clips, exclusion_re, alias_re, aliases):
    """reference_type -> {(clip_link, canonical_food_name): occurrence_count}."""
    facts = {'MENTION': defaultdict(int), 'DESCRIBED': defaultdict(int)}
    for clip in clips:
        for ref_type, text in (('MENTION', clip['subtitle_text']),
                               ('DESCRIBED', clip['description_text'])):
            if not text:
                continue
            if exclusion_re:
                text = exclusion_re.sub(' ', text)
            counts = defaultdict(int)
            for match in alias_re.finditer(text):
                counts[aliases[match.group(1).lower()]] += 1
            for food, count in counts.items():
                facts[ref_type][(clip['clip_link'], food)] += count
    return facts


def load_visual_facts():
    """VISUAL facts from the published sample frames: (clip_link, category) -> appearances."""
    facts = defaultdict(int)
    clip_category = {}
    for path in sorted(WEBSITE_FRAMES.glob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        category = slugify(data.get('slug') or path.stem)
        for frame in data.get('frames', []):
            link = frame.get('clip_link')
            if not link:
                continue
            facts[(link, category)] += 1
            clip_category[link] = category
    return facts, clip_category


def movie_key(clip):
    return f"{clip['movie_name']}|{clip['release_year']}"


def main():
    clips = load_clips()
    aliases, dictionary, category_flags, exclusions = load_seeds()
    exclusion_re, alias_re, alias_map = build_patterns(aliases, exclusions)
    text = text_facts(clips, exclusion_re, alias_re, alias_map)
    visual, _ = load_visual_facts()

    clip_by_link = {c['clip_link']: c for c in clips}
    # dim_movie.genre: the alphabetically first genre among a movie's clips.
    movie_genres = defaultdict(set)
    for clip in clips:
        if clip['genre']:
            movie_genres[movie_key(clip)].add(clip['genre'])
    movie_genre = {key: min(genres) for key, genres in movie_genres.items()}
    movie_meta = {}
    for clip in clips:
        movie_meta.setdefault(movie_key(clip), {
            'title': clip['movie_name'], 'year': clip['release_year']})

    # Unified fact rows: (clip_link, category, kind, food_name, occurrences)
    rows = []
    for ref_type in ('MENTION', 'DESCRIBED'):
        for (link, food), count in text[ref_type].items():
            info = dictionary.get(food)
            if not info:
                continue
            rows.append({'link': link, 'category': info['category'],
                         'kind': ref_type, 'food': food, 'count': count})
    for (link, category), count in visual.items():
        rows.append({'link': link, 'category': category, 'kind': 'VISUAL',
                     'food': None, 'count': count})

    def clip_of(link):
        return clip_by_link.get(link)

    # Q1: categories shown on screen most often (VISUAL occurrences).
    q1_counts = defaultdict(int)
    for row in rows:
        if row['kind'] == 'VISUAL':
            q1_counts[row['category']] += row['count']
    q1 = sorted(({'category': c, 'appearances': n} for c, n in q1_counts.items()),
                key=lambda r: -r['appearances'])

    # Q2: foods mentioned most often in dialogue (MENTION occurrences).
    q2_counts = defaultdict(int)
    for row in rows:
        if row['kind'] == 'MENTION':
            q2_counts[row['food']] += row['count']
    q2 = sorted(({'food': f, 'mentions': n} for f, n in q2_counts.items()),
                key=lambda r: -r['mentions'])[:20]

    # Q3: scenes where the same category is both mentioned and shown.
    mentioned = defaultdict(set)   # clip_link -> {category}
    mentioned_foods = defaultdict(lambda: defaultdict(set))  # link -> category -> {food}
    for row in rows:
        if row['kind'] == 'MENTION':
            mentioned[row['link']].add(row['category'])
            mentioned_foods[row['link']][row['category']].add(row['food'])
    shown = defaultdict(set)       # clip_link -> {category}
    for row in rows:
        if row['kind'] == 'VISUAL':
            shown[row['link']].add(row['category'])
    q3 = []
    for link in sorted(mentioned.keys() & shown.keys()):
        clip = clip_of(link)
        for category in sorted(mentioned[link] & shown[link]):
            q3.append({
                'movie': clip['movie_name'] if clip else link,
                'clip_title': clip['clip_title'] if clip else None,
                'category': category,
                'foods_mentioned': sorted(mentioned_foods[link][category]),
            })

    # Q4: food reference rate per 100 scenes by genre (movie-level genre).
    scenes_by_genre = defaultdict(int)
    refs_by_genre = defaultdict(int)
    for clip in clips:
        genre = movie_genre.get(movie_key(clip))
        if genre:
            scenes_by_genre[genre] += 1
    for row in rows:
        clip = clip_of(row['link'])
        if not clip:
            continue
        genre = movie_genre.get(movie_key(clip))
        if genre:
            refs_by_genre[genre] += row['count']
    q4 = sorted(
        ({'genre': g, 'scenes': scenes_by_genre[g], 'references': refs_by_genre[g],
          'refs_per_100_scenes': round(100.0 * refs_by_genre[g] / scenes_by_genre[g], 1)}
         for g in scenes_by_genre),
        key=lambda r: -r['refs_per_100_scenes'])

    # Q5: categories across the widest range of genres.
    genres_by_category = defaultdict(set)
    for row in rows:
        clip = clip_of(row['link'])
        if not clip:
            continue
        genre = movie_genre.get(movie_key(clip))
        if genre:
            genres_by_category[row['category']].add(genre)
    q5 = sorted(({'category': c, 'genres': sorted(g)} for c, g in genres_by_category.items()),
                key=lambda r: (-len(r['genres']), r['category']))

    # Q6: movies with the most food references.
    movie_stats = defaultdict(lambda: {'refs': 0, 'foods': set(), 'categories': set(), 'scenes': set()})
    for row in rows:
        clip = clip_of(row['link'])
        if not clip:
            continue
        stats = movie_stats[movie_key(clip)]
        stats['refs'] += row['count']
        stats['categories'].add(row['category'])
        stats['scenes'].add(row['link'])
        if row['food']:
            stats['foods'].add(row['food'])
    q6 = sorted(
        ({'movie': movie_meta[key]['title'], 'year': movie_meta[key]['year'],
          'genre': movie_genre.get(key), 'references': s['refs'],
          'foods': len(s['foods']), 'categories': len(s['categories']),
          'scenes': len(s['scenes'])}
         for key, s in movie_stats.items() if s['refs'] > 0),
        key=lambda r: -r['references'])[:10]

    # Q7: beverages vs solid food on screen (VISUAL occurrences).
    q7_counts = defaultdict(int)
    for row in rows:
        if row['kind'] == 'VISUAL':
            kind = 'beverage' if category_flags.get(row['category'], False) else 'solid food'
            q7_counts[kind] += row['count']
    q7 = sorted(({'kind': k, 'appearances': n} for k, n in q7_counts.items()),
                key=lambda r: -r['appearances'])

    mention_total = sum(n for n in q2_counts.values())
    described_total = sum(text['DESCRIBED'].values())
    frame_count = sum(len(json.loads(p.read_text(encoding='utf-8')).get('frames', []))
                      for p in WEBSITE_FRAMES.glob('*.json'))
    result = {
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'sample': True,
        'sources': ['sample_data/cinepile', 'dbt/seeds', 'examples/website'],
        'stats': {
            'food_categories': len(category_flags),
            'scenes_analysed': len(clips),
            'movies_analysed': len(movie_meta),
            'annotated_frames': frame_count,
            'mentions_found': mention_total,
            'described_found': described_total,
        },
        'answers': {'q1': q1, 'q2': q2, 'q3': q3, 'q4': q4, 'q5': q5, 'q6': q6, 'q7': q7},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Wrote {OUT.relative_to(ROOT)}')
    print(f"clips={len(clips)} mentions={mention_total} described={described_total} "
          f"visual_frames={frame_count} q3_rows={len(q3)}")


if __name__ == '__main__':
    main()
