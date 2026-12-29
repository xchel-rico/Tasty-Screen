"""Write sample website data in the publish_site format (see examples/website/README.md).

The website reads index.json and categories/<slug>.json from a cloud bucket.
Until the DAG publishes real data, this script writes files with the same shape
to examples/website/, so the website can be built against them.

Movies, years and clip links are real (from sample_data/). Timestamps, boxes and
confidences are made up, so every file has "sample": true. Images are
placeholders at the size of a real frame: frames have copyright and stay out of Git.

Run from the repository root:

    python scripts/make_website_sample.py
"""
import csv
import hashlib
import json
import random
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'examples/website'
UPDATED_AT = '2026-12-11T00:00:00Z'  # fixed, so reruns give identical files
FRAME_SIZES = [(854, 480), (640, 360)]  # the two sizes of our CinePile frames
EMPTY_CATEGORY = 'soup'  # left without frames to show the empty state


def slugify(name):
    return name.replace(' ', '-')


def load_categories():
    with (ROOT / 'dbt/seeds/food_categories.csv').open(newline='', encoding='utf-8') as f:
        return [{'slug': slugify(row['food_category']), 'name': row['food_category'],
                 'is_beverage': row['is_beverage'] == 'true'} for row in csv.DictReader(f)]


def load_food_clips():
    with (ROOT / 'sample_data/cinepile/sample_clips.csv').open(newline='', encoding='utf-8') as f:
        food_links = [row['yt_clip_link'] for row in csv.DictReader(f) if row['role'] == 'food']
    clips = {}
    for row in pq.read_table(ROOT / 'sample_data/cinepile/cinepile_sample.parquet').to_pylist():
        link = row['yt_clip_link']
        year = str(row['year'])  # the column mixes text and numbers
        if link in food_links and link not in clips and row['movie_name'] and year.isdigit():
            clips[link] = {'movie': row['movie_name'].strip(), 'year': int(year), 'clip_link': link}
    return [clips[link] for link in food_links if link in clips]


def make_box(rng, label):
    width, height = round(rng.uniform(0.08, 0.3), 3), round(rng.uniform(0.08, 0.3), 3)
    return {'label': label, 'confidence': round(rng.uniform(0.4, 0.95), 2),
            'x': round(rng.uniform(0, 1 - width), 3), 'y': round(rng.uniform(0, 1 - height), 3),
            'width': width, 'height': height}


def make_frames(rng, category, clips):
    frames = []
    for clip in rng.sample(clips, rng.randint(2, 6)):
        width, height = rng.choice(FRAME_SIZES)
        timestamp = 2 * rng.randint(1, 60)  # one frame every 2 s
        frame_id = hashlib.sha256(f"{clip['clip_link']}|{timestamp}".encode()).hexdigest()[:16]
        frames.append({
            'id': frame_id,
            'image': f"https://placehold.co/{width}x{height}/png?text={category['slug']}",
            'width': width, 'height': height,
            **clip, 'timestamp_sec': timestamp,
            'detections': [make_box(rng, category['name']) for _ in range(rng.randint(1, 2))],
        })
    return sorted(frames, key=lambda frame: (frame['movie'], frame['timestamp_sec']))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def main():
    rng = random.Random(42)
    clips = load_food_clips()
    index, all_frames = [], []
    for category in load_categories():
        frames = [] if category['slug'] == EMPTY_CATEGORY else make_frames(rng, category, clips)
        for frame in frames:
            frame['youtube_link'] = f"{frame['clip_link']}&t={frame['timestamp_sec']}s"
            all_frames.append((category['slug'], frame))
        write_json(OUT / 'categories' / f"{category['slug']}.json",
                   {'sample': True, **category, 'updated_at': UPDATED_AT, 'frames': frames})
        index.append({**category, 'frames': len(frames),
                      'movies': len({(frame['movie'], frame['year']) for frame in frames})})
    write_json(OUT / 'index.json', {'sample': True, 'updated_at': UPDATED_AT,
                                    'model_version': 'sample', 'categories': index})
    write_json(OUT / 'movies.json', {'sample': True, 'updated_at': UPDATED_AT,
                                     'movies': make_movies(all_frames, [c['slug'] for c in index])})
    print(f'Wrote {len(index)} categories to {OUT.relative_to(ROOT)}')


def make_movies(all_frames, slugs):
    """Same shape as movies.json from publish_site: each movie with its frames, without boxes."""
    movies = {}
    for slug, frame in all_frames:
        movie = movies.setdefault((frame['movie'], frame['year']), {})
        entry = movie.setdefault(frame['id'], {
            key: frame[key] for key in ('id', 'image', 'clip_link', 'timestamp_sec', 'youtube_link')})
        entry.setdefault('categories', []).append(slug)
    result = []
    for (title, year), frames in movies.items():
        frames = sorted(frames.values(), key=lambda f: (f['clip_link'], f['timestamp_sec']))
        counts = {s: sum(s in f['categories'] for f in frames) for s in slugs}
        result.append({'movie': title, 'year': year, 'frames': len(frames),
                       'clips': len({f['clip_link'] for f in frames}),
                       'categories': [{'slug': s, 'frames': n} for s, n in counts.items() if n],
                       'frame_list': frames})
    return sorted(result, key=lambda m: (-m['frames'], m['movie'], m['year']))


if __name__ == '__main__':
    main()
