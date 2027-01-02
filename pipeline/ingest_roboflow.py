"""Import a Roboflow YOLOv8 ZIP into bronze, retaining image bytes and labels."""
import argparse
import hashlib
import math
import re
import zipfile
from pathlib import Path, PurePosixPath

import yaml
from psycopg.types.json import Jsonb

from pipeline.common import ROOT, connect


def jpeg_size(data):
    """Read width and height from a JPEG start-of-frame marker."""
    if data[:2] != b'\xff\xd8':
        raise ValueError('not a JPEG image')
    i = 2
    while i < len(data):
        if data[i] != 0xff:
            raise ValueError('invalid JPEG marker')
        while i < len(data) and data[i] == 0xff:
            i += 1
        marker = data[i]
        i += 1
        if marker in (0x01, 0xd8, 0xd9) or 0xd0 <= marker <= 0xd7:
            continue
        length = int.from_bytes(data[i:i+2], 'big')
        if length < 2 or i + length > len(data):
            raise ValueError('invalid JPEG segment')
        if marker in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
            return int.from_bytes(data[i+5:i+7], 'big'), int.from_bytes(data[i+3:i+5], 'big')
        i += length
    raise ValueError('JPEG dimensions not found')


def read_export(path):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        yaml_files = [i for i in infos if i.filename == 'data.yaml']
        if not yaml_files or len({archive.read(i) for i in yaml_files}) != 1:
            raise ValueError('data.yaml missing or inconsistent')
        config = yaml.safe_load(archive.read(yaml_files[0]))
        names = config['names']
        if not isinstance(names, list) or len(names) != config['nc']:
            raise ValueError('invalid class names in data.yaml')
        meta = config['roboflow']
        dataset = f"{meta['workspace']}/{meta['project']}/{meta['version']}"
        if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+', dataset):
            raise ValueError('invalid dataset identifier')
        files = {}
        for info in infos:
            parts = PurePosixPath(info.filename).parts
            if len(parts) == 3 and parts[0] in ('train', 'valid', 'test') and parts[1] in ('images', 'labels'):
                if parts[2] in ('.', '..') or info.filename in files:
                    raise ValueError(f'duplicate or invalid member: {info.filename}')
                files[info.filename] = info
            elif info.filename not in ('data.yaml', 'README.roboflow.txt') and not info.is_dir():
                raise ValueError(f'unexpected ZIP member: {info.filename}')
        images = sorted(n for n in files if '/images/' in n and n.lower().endswith(('.jpg', '.jpeg')))
        labels = {n for n in files if '/labels/' in n and n.endswith('.txt')}
        expected = {str(PurePosixPath(n).parent.parent / 'labels' / (PurePosixPath(n).stem + '.txt')) for n in images}
        if not images or labels != expected or len(files) != len(images) + len(labels):
            raise ValueError('images and labels must match one-to-one')
        rows = []
        extracted = {}
        for image in images:
            label = str(PurePosixPath(image).parent.parent / 'labels' / (PurePosixPath(image).stem + '.txt'))
            image_data = archive.read(files[image])
            width, height = jpeg_size(image_data)
            if width <= 0 or height <= 0:
                raise ValueError(f'invalid dimensions: {image}')
            label_data = archive.read(files[label])
            annotations = []
            for line in label_data.decode('utf-8').splitlines():
                values = line.split()
                if len(values) != 5:
                    raise ValueError(f'invalid label: {label}: {line}')
                cls = int(values[0])
                x, y, w, h = map(float, values[1:])
                if (cls < 0 or cls >= len(names) or not all(math.isfinite(v) for v in (x, y, w, h))
                        or w <= 0 or h <= 0 or x-w/2 < -1e-8 or y-h/2 < -1e-8
                        or x+w/2 > 1+1e-8 or y+h/2 > 1+1e-8):
                    raise ValueError(f'invalid box: {label}: {line}')
                annotations.append({'label': names[cls], 'x': x, 'y': y, 'width': w, 'height': h})
            parts = PurePosixPath(image).parts
            image_id = hashlib.sha256(f'{dataset}/{image}'.encode()).hexdigest()
            digest = hashlib.sha256(image_data).hexdigest()
            rows.append((image_id, dataset, parts[0], parts[2], digest, image_data, width, height, Jsonb(annotations)))
            extracted[image], extracted[label] = image_data, label_data
        extracted['data.yaml'] = archive.read(yaml_files[0])
        if 'README.roboflow.txt' in archive.namelist():
            extracted['README.roboflow.txt'] = archive.read('README.roboflow.txt')
        return dataset, names, rows, extracted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('zip', type=Path)
    args = parser.parse_args()
    dataset, names, rows, files = read_export(args.zip)
    output = ROOT / 'data/bronze/roboflow' / dataset
    for path, body in files.items():
        target = output / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT food_category FROM gold.dim_food_category')
            known = {row[0] for row in cur.fetchall()}
            if set(names) != known:
                raise ValueError(f'dataset classes do not match warehouse categories: {set(names) ^ known}')
            cur.execute('DELETE FROM bronze.annotated_images WHERE dataset_id = %s', (dataset,))
            cur.executemany('INSERT INTO bronze.annotated_images VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)', rows)
    print(f'Imported {len(rows)} images from {dataset}; extracted to {output.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
