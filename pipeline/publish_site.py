"""Publish the website data: the frames with detections and the JSON files.

Reads gold.web_category_frames and writes the files described in
examples/website/README.md:

    frames/<sha256>.jpg         each frame with at least one detection
    categories/<slug>.json      the frames of one category, with their boxes
    movies.json                 each movie with its categories and frames
    stats.json                  answers to Q1-Q7 and summary counts (pipeline/site_stats.py)
    index.json                  the 11 categories with their counts

If WEB_BUCKET is set, the files go to that S3-compatible bucket (Cloudflare R2).
Otherwise they are written to data/web/, so the step also runs offline.

Frames are named by their checksum, so a frame that is already there is not
uploaded again. The JSON files are written last, so the website never points
at an image that is missing.
"""
import argparse
import hashlib
import json
import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from pipeline.common import connect
from pipeline.site_stats import load_stats

ROOT = Path(__file__).resolve().parents[1]
LOCAL_OUT = ROOT / 'data/web'


class LocalTarget:
    """Writes the files to data/web/; the image URLs are relative paths."""

    def __init__(self):
        self.base_url = ''

    def exists(self, key):
        return (LOCAL_OUT / key).is_file()

    def put(self, key, body, content_type):
        path = LOCAL_OUT / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)


class BucketTarget:
    """Uploads the files to an S3-compatible bucket with boto3."""

    def __init__(self, bucket, prefix='frames/'):
        import boto3  # only needed when a bucket is configured

        self.bucket = bucket
        self.base_url = os.environ['WEB_PUBLIC_URL'].rstrip('/') + '/'
        self.s3 = boto3.client(
            's3',
            endpoint_url=os.environ['S3_ENDPOINT_URL'],
            aws_access_key_id=os.environ['S3_ACCESS_KEY_ID'],
            aws_secret_access_key=os.environ['S3_SECRET_ACCESS_KEY'],
        )
        # one listing at the start instead of one request per frame
        pages = self.s3.get_paginator('list_objects_v2').paginate(Bucket=bucket, Prefix=prefix)
        self.existing = {obj['Key'] for page in pages for obj in page.get('Contents', [])}

    def exists(self, key):
        return key in self.existing

    def put(self, key, body, content_type):
        # frames never change (named by content); JSON changes after every run
        cache = 'public, max-age=31536000, immutable' if key.startswith(('frames/', 'dataset-examples/frames/')) else 'no-cache'
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=body,
                           ContentType=content_type, CacheControl=cache)


def load_rows():
    with connect() as conn:
        categories = dict(conn.execute(
            'SELECT food_category, is_beverage FROM gold.dim_food_category').fetchall())
        cur = conn.execute('SELECT * FROM gold.web_category_frames ORDER BY movie, timestamp_sec, detection_id')
        columns = [c.name for c in cur.description]
        rows = [dict(zip(columns, row)) for row in cur.fetchall()]
    # same order as the seed, like the example files
    with (ROOT / 'dbt/seeds/food_categories.csv').open(encoding='utf-8') as f:
        order = [line.split(',')[0] for line in f.read().splitlines()[1:] if line]
    return [(name, categories[name]) for name in order], rows


def upload_frames(target, rows):
    """Uploads each frame once. Checks the image is the one gold refers to."""
    frames = {row['image_key']: row for row in rows}
    uploaded = 0
    for key, row in frames.items():
        if target.exists(key):
            continue
        body = (ROOT / row['image_path']).read_bytes()
        if hashlib.sha256(body).hexdigest() != row['image_sha256']:
            raise ValueError(f"{row['image_path']} changed since it was processed (checksum mismatch)")
        target.put(key, body, 'image/jpeg')
        uploaded += 1
    return len(frames), uploaded


def youtube_at(clip_link, seconds):
    """Link that opens the clip at the second of the frame (YouTube's t parameter)."""
    return f"{clip_link}{'&' if '?' in clip_link else '?'}t={int(seconds)}s"


def category_frames(target, rows):
    """Groups the boxes of one category by frame, in the shape of categories/<slug>.json."""
    frames = {}
    for row in rows:
        frame = frames.setdefault(row['frame_id'], {
            'id': row['frame_id'],
            'image': target.base_url + row['image_key'],
            'width': row['width'], 'height': row['height'],
            'movie': row['movie'], 'year': row['year'], 'clip_link': row['clip_link'],
            'timestamp_sec': float(row['timestamp_sec']),
            'youtube_link': youtube_at(row['clip_link'], row['timestamp_sec']),
            'detections': [],
        })
        frame['detections'].append({
            'label': row['category_name'], 'confidence': float(row['confidence']),
            'x': float(row['box_x']), 'y': float(row['box_y']),
            'width': float(row['box_width']), 'height': float(row['box_height']),
        })
    return list(frames.values())


def movie_entries(target, rows, slugs):
    """One entry per movie for movies.json: its categories and its frames, without boxes."""
    movies = {}
    for row in rows:
        movie = movies.setdefault((row['movie'], row['year']), {
            'movie': row['movie'], 'year': row['year'], 'frames': {}})
        frame = movie['frames'].setdefault(row['frame_id'], {
            'id': row['frame_id'],
            'image': target.base_url + row['image_key'],
            'clip_link': row['clip_link'],
            'timestamp_sec': float(row['timestamp_sec']),
            'youtube_link': youtube_at(row['clip_link'], row['timestamp_sec']),
            'categories': set(),
        })
        frame['categories'].add(row['category_slug'])
    result = []
    for movie in movies.values():
        frames = sorted(movie['frames'].values(), key=lambda f: (f['clip_link'], f['timestamp_sec']))
        for frame in frames:
            frame['categories'] = [s for s in slugs if s in frame['categories']]  # seed order
        counts = {s: sum(s in f['categories'] for f in frames) for s in slugs}
        result.append({
            'movie': movie['movie'], 'year': movie['year'],
            'frames': len(frames),
            'clips': len({f['clip_link'] for f in frames}),
            'categories': [{'slug': s, 'frames': n} for s, n in counts.items() if n],
            'frame_list': frames,
        })
    # most frames first; ties by title so the file does not change between runs
    return sorted(result, key=lambda m: (-m['frames'], m['movie'], m['year'] or 0))


def to_json(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--mode', choices=['sample', 'full'], required=True)
    parser.add_argument('--batch', required=True, help='not used; the DAG passes it to every step')
    args = parser.parse_args()

    bucket = os.environ.get('WEB_BUCKET')
    target = BucketTarget(bucket) if bucket else LocalTarget()
    categories, rows = load_rows()
    total, uploaded = upload_frames(target, rows)

    by_category = defaultdict(list)
    for row in rows:
        by_category[row['category_name']].append(row)
    updated_at = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    sample = args.mode == 'sample'
    index = []
    for name, is_beverage in categories:
        slug = name.replace(' ', '-')
        frames = category_frames(target, by_category[name])
        info = {'slug': slug, 'name': name, 'is_beverage': is_beverage}
        target.put(f'categories/{slug}.json', to_json(
            {'sample': sample, **info, 'updated_at': updated_at, 'frames': frames}), 'application/json')
        index.append({**info, 'frames': len(frames),
                      'movies': len({(f['movie'], f['year']) for f in frames})})
    slugs = [name.replace(' ', '-') for name, _ in categories]
    movies = movie_entries(target, rows, slugs)
    target.put('movies.json', to_json(
        {'sample': sample, 'updated_at': updated_at, 'movies': movies}), 'application/json')
    with connect() as conn:
        stats, answers = load_stats(conn)
    target.put('stats.json', to_json({'sample': sample, 'updated_at': updated_at,
                                      'stats': stats, 'answers': answers}), 'application/json')
    model_versions = sorted({row['model_version'] for row in rows})
    target.put('index.json', to_json({
        'sample': sample, 'updated_at': updated_at,
        'model_version': model_versions[0] if model_versions else None,
        'categories': index,
    }), 'application/json')

    where = f'bucket {bucket}' if bucket else LOCAL_OUT.relative_to(ROOT)
    print(f'Published {len(rows)} detections in {total} frames to {where} ({uploaded} new images).')


if __name__ == '__main__':
    main()
