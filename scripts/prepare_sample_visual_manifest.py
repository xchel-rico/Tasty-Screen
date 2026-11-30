"""Create a visual manifest from downloaded sample frames, preserving clip URLs.

Run vision/scripts/download_frames.py first. Only successfully extracted clips
are included; the script reports missing clips and never overwrites a manifest.
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]


def checksum(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').digest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', required=True)
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--limit', type=int, default=0, help='maximum number of clips; 0 means all remaining')
    args = parser.parse_args()
    if not re.fullmatch(r'sample_[A-Za-z0-9_-]{1,33}', args.batch):
        parser.error('batch must start with sample_ and be at most 40 characters')
    if args.offset < 0 or args.limit < 0:
        parser.error('offset and limit must be nonnegative')
    manifest = ROOT / 'data/bronze/frame_manifests' / (args.batch + '.json')
    if manifest.exists():
        parser.error(f'manifest already exists: {manifest}')
    with (ROOT / 'sample_data/cinepile/sample_clips.csv').open(newline='', encoding='utf-8') as f:
        clips = list(csv.DictReader(f))
    clips = clips[args.offset:args.offset + args.limit if args.limit else None]
    source = ROOT / 'data/bronze/sample_visual'
    with (source / 'download_log.csv').open(newline='', encoding='utf-8') as f:
        successful = {row['video_id'] for row in csv.DictReader(f) if row['status'] == 'ok'}
    frames, missing = [], []
    for clip in clips:
        url = clip['yt_clip_link']
        vid = parse_qs(urlparse(url).query).get('v', [''])[0]
        if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
            raise ValueError(f'invalid video id: {url}')
        images = sorted((source / 'frames' / vid).glob(vid + '_*.jpg')) if vid in successful else []
        if not images:
            missing.append(vid)
            continue
        target_dir = ROOT / 'data/bronze/images/sample' / vid
        target_dir.mkdir(parents=True, exist_ok=True)
        for image in images:
            match = re.fullmatch(re.escape(vid) + r'_(\d+)\.jpg', image.name)
            if match is None:
                raise ValueError(f'invalid frame name: {image}')
            target = target_dir / image.name
            if target.exists():
                if checksum(target) != checksum(image):
                    raise ValueError(f'existing image differs: {target}')
            else:
                shutil.copy2(image, target)
            frames.append({'path': target.relative_to(ROOT).as_posix(), 'clip_link': url,
                           'frame_time_sec': int(match.group(1))})
    if not frames:
        raise ValueError('no successful frames were found')
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with manifest.open('x', encoding='utf-8') as f:
        json.dump(frames, f, indent=2)
        f.write('\n')
    print(f'{len(clips) - len(missing)}/{len(clips)} clips, {len(frames)} frames: {manifest}')
    if missing:
        print('No frames for:', ', '.join(missing))


if __name__ == '__main__':
    main()
