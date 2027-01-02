"""Download this batch's CinePile clips and prepare the visual frame manifest."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
FPS_STEP = 2
DROP_END = 10


def video_id(link):
    url = urlparse(link)
    host = (url.hostname or '').lower()
    if url.scheme not in ('http', 'https'):
        raise ValueError(f'Unsupported clip URL: {link}')
    if host in ('youtube.com', 'www.youtube.com', 'm.youtube.com') and url.path == '/watch':
        ids = parse_qs(url.query).get('v', [])
        vid = ids[0] if len(ids) == 1 else ''
    elif host in ('youtu.be', 'www.youtu.be'):
        vid = url.path.removeprefix('/')
    else:
        vid = ''
    if not re.fullmatch(r'[A-Za-z0-9_-]{11}', vid):
        raise ValueError(f'Unsupported clip URL: {link}')
    return vid


def extract_clip(link, destination):
    """Publish a directory only after the entire clip has been extracted."""
    vid = video_id(link)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_dir():
        return
    with tempfile.TemporaryDirectory(prefix='.extract-', dir=destination.parent) as work:
        work = Path(work)
        subprocess.run([sys.executable, '-m', 'yt_dlp', '--no-playlist', '--no-progress',
                        '--no-part', '-f', 'bv*[height<=480]/bv*/b',
                        '-o', str(work / 'video.%(ext)s'), link],
                       check=True, capture_output=True, text=True, timeout=600)
        videos = list(work.glob('video.*'))
        if len(videos) != 1:
            raise ValueError('download did not produce exactly one video')
        duration = float(subprocess.run(
            ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(videos[0])],
            check=True, capture_output=True, text=True, timeout=60).stdout.strip())
        if not 0 < duration < float('inf'):
            raise ValueError('invalid video duration')
        frames = work / 'frames'
        frames.mkdir()
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-t', str(max(duration - DROP_END, FPS_STEP)),
                        '-i', str(videos[0]), '-vf', f'fps=1/{FPS_STEP}', '-q:v', '3',
                        str(frames / '%04d.jpg')], check=True, capture_output=True, text=True, timeout=600)
        images = sorted(frames.glob('*.jpg'))
        if not images:
            raise ValueError('video yielded no frames')
        for image in images:
            second = (int(image.stem) - 1) * FPS_STEP
            image.rename(frames / f'{vid}_{second:04d}.jpg')
        frames.rename(destination)


def prepare(links, mode, batch):
    if not re.fullmatch(r'(?:sample|full)_[A-Za-z0-9_-]{1,33}', batch) or not batch.startswith(mode + '_'):
        raise ValueError('invalid batch ID')
    manifest = ROOT / 'data/bronze/frame_manifests' / f'{batch}.json'
    links = sorted(set(links))
    if not links:
        # A previous attempt may have produced a manifest before bronze was reloaded.
        manifest.unlink(missing_ok=True)
        print(f'No CinePile clips in {batch}; visual processing will be skipped.')
        return
    for program in ('ffmpeg', 'ffprobe'):
        if not shutil.which(program):
            raise RuntimeError(f'{program} is required for frame extraction')
    frames, failed = [], []
    for link in links:
        try:
            vid = video_id(link)
            # Different source URLs can refer to the same video; keep their paths distinct.
            key = hashlib.sha256(link.encode()).hexdigest()[:20]
            destination = ROOT / 'data/bronze/images' / mode / batch / key
            extract_clip(link, destination)
            images = sorted(destination.glob(f'{vid}_*.jpg'))
            if not images:
                raise ValueError('completed clip has no frames')
            clip_frames = []
            for image in images:
                match = re.fullmatch(re.escape(vid) + r'_(\d+)\.jpg', image.name)
                if not match:
                    raise ValueError(f'invalid frame name: {image.name}')
                clip_frames.append({'path': image.relative_to(ROOT).as_posix(), 'clip_link': link,
                                    'frame_time_sec': int(match.group(1))})
            frames.extend(clip_frames)
            print(f'{link}: {len(images)} frames', flush=True)
        except (ValueError, subprocess.SubprocessError) as exc:
            detail = exc.stderr if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
            print(f'Could not process {link}: {detail.strip()[-500:]}', file=sys.stderr, flush=True)
            failed.append(link)
    if not frames:
        raise RuntimeError(f'No frames extracted from {len(links)} clips; see errors above')
    manifest.parent.mkdir(parents=True, exist_ok=True)
    temp_name = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=manifest.parent, delete=False) as out:
            temp_name = out.name
            json.dump(frames, out, indent=2)
            out.write('\n')
        os.replace(temp_name, manifest)
    finally:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)
    print(f'Wrote {len(frames)} frames from {len(links) - len(failed)}/{len(links)} clips to {manifest}')


def main():
    from pipeline.common import connect, parse_args
    args = parse_args(__doc__)
    with connect() as conn:
        links = [row[0] for row in conn.execute(
            'SELECT DISTINCT yt_clip_link FROM bronze.cinepile_rows WHERE batch_id = %s AND yt_clip_link IS NOT NULL',
            (args.batch,))]
    prepare(links, args.mode, args.batch)


if __name__ == '__main__':
    main()
