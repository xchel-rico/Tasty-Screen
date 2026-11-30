"""Run a supplied RF-DETR checkpoint on bronze frames and write silver detections."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile

ROOT = Path(__file__).resolve().parents[1]
IMAGE_ROOT = ROOT / 'data/bronze/images'
WEIGHTS = ROOT / 'vision/models/weights.pt'
VARIANTS = ('RFDETRNano', 'RFDETRSmall', 'RFDETRMedium', 'RFDETRLarge', 'RFDETRBase')


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    with Path(path).open(encoding='utf-8') as stream:
        return json.load(stream)


def image_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError('frame path must be a project-relative path')
    path = (ROOT / value).resolve()
    if not path.is_relative_to(IMAGE_ROOT.resolve()) or not path.is_file():
        raise ValueError(f'frame must be an existing image in data/bronze/images: {value}')
    if path.suffix.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
        raise ValueError(f'unsupported image: {value}')
    if path.relative_to(ROOT.resolve()).as_posix() != value:
        raise ValueError(f'frame path must be canonical and relative to the project: {value}')
    return path


def validate_frames(frames):
    if not isinstance(frames, list) or not frames:
        raise ValueError('frame manifest must be a nonempty JSON array')
    seen = set()
    for frame in frames:
        if not isinstance(frame, dict):
            raise ValueError('each frame must be an object')
        clip, t = frame.get('clip_link'), frame.get('frame_time_sec')
        if not isinstance(clip, str) or not clip.strip() or len(clip) > 255:
            raise ValueError('clip_link must be nonempty text of at most 255 characters')
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t) or t < 0:
            raise ValueError('frame_time_sec must be a nonnegative finite number')
        path = image_path(frame.get('path'))
        if path in seen:
            raise ValueError(f'duplicate frame: {frame["path"]}')
        seen.add(path)


def validate_mapping(mapping):
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError('class map must be a nonempty JSON object keyed by class ID')
    for key, entry in mapping.items():
        if not isinstance(key, str) or not key.isascii() or not key.isdigit() or str(int(key)) != key:
            raise ValueError(f'invalid numeric class ID: {key!r}')
        if not isinstance(entry, dict):
            raise ValueError(f'class {key} must map to an object')
        for field in ('original_label', 'food_category'):
            value = entry.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 100:
                raise ValueError(f'class {key}: {field} must be nonempty text up to 100 characters')


def make_mapping(config, offset):
    if isinstance(config, list):
        if offset is None:
            offset = 0
        if offset not in (0, 1):
            raise ValueError('an ordered class list requires --class-id-offset 0 or 1 from the training dataset')
        mapping = {str(index + offset): entry for index, entry in enumerate(config)}
    else:
        if offset is not None:
            raise ValueError('--class-id-offset applies only to an ordered class list')
        mapping = config
    validate_mapping(mapping)
    return mapping


def silver_records(raw, mapping):
    """Validate and normalize individual boxes; preserve frames with no detections."""
    validate_mapping(mapping)
    clips = {}
    for frame in raw['frames']:
        output = {key: frame[key] for key in ('path', 'clip_link', 'frame_time_sec', 'image_sha256', 'width', 'height')}
        output['detections'] = []
        for detection in frame['detections']:
            class_id = detection['class_id']
            entry = mapping.get(str(class_id))
            if entry is None:
                raise ValueError(f'no class mapping for model class ID {class_id}')
            box, confidence = detection['bbox_xyxy'], detection['confidence']
            if len(box) != 4 or not all(math.isfinite(v) for v in box) or not math.isfinite(confidence):
                raise ValueError('non-finite or invalid detector output')
            x1, y1, x2, y2 = box
            if not 0 <= confidence <= 1 or not (0 <= x1 < x2 <= frame['width'] and 0 <= y1 < y2 <= frame['height']):
                raise ValueError(f'detection is outside the image or confidence range: {frame["path"]}')
            output['detections'].append({
                'class_id': class_id, 'original_label': entry['original_label'],
                'food_category': entry['food_category'],
                'confidence': confidence, 'bbox_xyxy': box,
            })
        clips.setdefault(output['clip_link'], []).append(output)
    return {'format_version': 1, 'model': raw['model'], 'batch_id': raw['batch_id'],
            'class_mapping': mapping,
            'clips': [{'clip_link': clip, 'frames': frames} for clip, frames in clips.items()]}


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        name = stream.name
        try:
            json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.write('\n')
            stream.flush()
            os.replace(name, path)
        except BaseException:
            os.unlink(name)
            raise


def process(args):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', args.batch):
        raise ValueError('batch ID must contain 1–40 letters, digits, hyphens or underscores')
    if not 0 < args.confidence <= 1:
        raise ValueError('confidence must be greater than zero and at most one')
    if args.resolution is not None and args.resolution <= 0:
        raise ValueError('resolution must be positive')
    frames = read_json(args.manifest)
    validate_frames(frames)
    mapping = make_mapping(read_json(args.class_map), args.class_id_offset)
    if not WEIGHTS.is_file():
        raise ValueError(f'checkpoint missing: {WEIGHTS}')
    output_id = getattr(args, 'output_id', None) or args.batch
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', output_id):
        raise ValueError('output ID must contain 1–80 letters, digits, hyphens or underscores')
    raw_path = ROOT / 'data/bronze/detections' / f'{output_id}.json'
    silver_path = ROOT / 'data/silver/visual_detections' / f'{output_id}.json'
    if raw_path.exists() or silver_path.exists():
        raise ValueError('batch output already exists; choose a new batch ID to preserve it')

    # The checkpoint is a PyTorch file: only load checkpoints from a trusted source.
    from PIL import Image, ImageOps
    import rfdetr
    model_class = getattr(rfdetr, args.variant, None)
    if model_class is None:
        raise ValueError(f'{args.variant} is not available in the installed RF-DETR version')
    settings = {'pretrain_weights': str(WEIGHTS), 'device': 'cpu'}
    if args.resolution is not None:
        settings['resolution'] = args.resolution
    model = model_class(**settings)
    weights_hash = sha256(WEIGHTS)
    config_hash = hashlib.sha256(json.dumps({'weights': weights_hash, 'variant': args.variant,
        'resolution': args.resolution, 'confidence': args.confidence, 'mapping': mapping},
        sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:16]
    raw = {'format_version': 1, 'batch_id': args.batch,
           'model': {'name': 'RF-DETR', 'variant': args.variant, 'version': config_hash,
                     'weights_sha256': weights_hash, 'resolution': args.resolution,
                     'confidence_threshold': args.confidence}, 'frames': []}
    for frame_number, item in enumerate(frames, 1):
        path = image_path(item['path'])
        checksum = sha256(path)
        with Image.open(path) as img:
            # Work in the displayed pixel coordinate system, including EXIF orientation.
            img = ImageOps.exif_transpose(img).convert('RGB')
            width, height = img.size
            detections = model.predict(img, threshold=args.confidence)
        if checksum != sha256(path):
            raise ValueError(f'image changed during inference: {item["path"]}')
        if len(detections.xyxy) == 0:
            boxes, ids, scores = [], [], []
        elif detections.class_id is None or detections.confidence is None:
            raise ValueError('model returned detections without class IDs or confidence')
        else:
            boxes, ids, scores = detections.xyxy, detections.class_id, detections.confidence
        if not (len(boxes) == len(ids) == len(scores)):
            raise ValueError('model returned inconsistent detection arrays')
        raw['frames'].append({'path': item['path'], 'clip_link': item['clip_link'],
            'frame_time_sec': item['frame_time_sec'], 'image_sha256': checksum,
            'width': width, 'height': height,
            'detections': [{'class_id': int(cid), 'confidence': float(conf),
                            'bbox_xyxy': [float(v) for v in box]}
                           for box, cid, conf in zip(boxes, ids, scores)]})
        if frame_number % 50 == 0 or frame_number == len(frames):
            print(f'Inference: {frame_number}/{len(frames)} frames', flush=True)
    if weights_hash != sha256(WEIGHTS):
        raise ValueError('checkpoint changed during inference')
    # Preserve raw detector output even if an unknown class or invalid box blocks silver.
    atomic_json(raw_path, raw)
    silver = silver_records(raw, mapping)
    atomic_json(silver_path, silver)
    print(f'Processed {len(frames)} frames; wrote {raw_path} and {silver_path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, help='JSON array of bronze frames')
    parser.add_argument('--class-map', default='vision/configs/food_class_order.json', help='JSON mapping from numeric class IDs to food labels')
    parser.add_argument('--class-id-offset', type=int, choices=(0, 1), help='first class ID for an ordered class list')
    parser.add_argument('--variant', default='RFDETRSmall', choices=VARIANTS, help='RF-DETR variant used for training')
    parser.add_argument('--resolution', type=int, default=512, help='training input resolution')
    parser.add_argument('--batch', required=True)
    parser.add_argument('--output-id', help='unique file identifier, defaults to batch')
    parser.add_argument('--confidence', type=float, default=0.4)
    args = parser.parse_args()
    try:
        process(args)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        parser.exit(1, f'Visual processing failed: {exc}\n')


if __name__ == '__main__':
    main()
