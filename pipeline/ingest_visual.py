"""Run visual inference for a weekly batch when its frame manifest exists."""
import json
import os
import subprocess
import tempfile
import uuid

from psycopg.types.json import Jsonb
from pipeline.common import ROOT, connect, parse_args
from pipeline.visual_silver import read_json, validate_frames


def main():
    args = parse_args('Process the optional visual frame manifest for this batch')
    manifest = ROOT / 'data/bronze/frame_manifests' / f'{args.batch}.json'
    if not manifest.is_file():
        print(f'No frame manifest at {manifest}; visual processing skipped.')
        return
    frames = read_json(manifest)
    validate_frames(frames)
    links = {frame['clip_link'] for frame in frames}
    with connect() as conn:
        present = {row[0] for row in conn.execute(
            "SELECT DISTINCT yt_clip_link FROM bronze.cinepile_rows WHERE batch_id LIKE %s AND yt_clip_link = ANY(%s)",
            (args.mode + r'\_%', list(links)))}
        missing = links - present
        if missing:
            raise ValueError(f'Frame clips not present in {args.mode} CinePile bronze: {sorted(missing)}')
    output_id = f'{args.batch}_{uuid.uuid4().hex[:12]}'
    # Use the validated snapshot so a concurrently edited manifest cannot change
    # which clips are processed after the database membership check.
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix='.json') as snapshot:
        json.dump(frames, snapshot)
        snapshot.flush()
        cmd = [os.environ.get('VISUAL_PYTHON', '/opt/visual/venv/bin/python'), '-m', 'pipeline.visual_silver',
               '--manifest', snapshot.name, '--batch', args.batch, '--output-id', output_id,
               '--confidence', os.environ.get('VISUAL_CONFIDENCE', '0.40')]
        subprocess.run(cmd, cwd=ROOT, check=True)
    raw = read_json(ROOT / 'data/bronze/detections' / f'{output_id}.json')
    silver = read_json(ROOT / 'data/silver/visual_detections' / f'{output_id}.json')
    with connect() as conn:
        conn.execute('''INSERT INTO bronze.visual_batches (batch_id, raw_output, silver_output)
                        VALUES (%s, %s, %s)
                        ON CONFLICT (batch_id) DO UPDATE SET raw_output=EXCLUDED.raw_output,
                          silver_output=EXCLUDED.silver_output, processed_at=now()''',
                     (args.batch, Jsonb(raw), Jsonb(silver)))
    print(f'Loaded visual results for {len(frames)} frames in {args.batch}.')


if __name__ == '__main__':
    main()
