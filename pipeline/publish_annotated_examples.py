"""Publish human-annotated dataset examples without changing prediction data."""
import argparse
import hashlib
import os
from collections import defaultdict

from pipeline.common import connect
from pipeline.publish_site import BucketTarget, LocalTarget, to_json


def build_examples(rows, target):
    categories = defaultdict(dict)
    images = {}
    for row in rows:
        (image_id, filename, split, digest, body, width, height,
         category, x, y, box_width, box_height) = row
        body = bytes(body)
        if hashlib.sha256(body).hexdigest() != digest:
            raise ValueError(f'Image checksum mismatch: {image_id}')
        key = f'dataset-examples/frames/{digest}.jpg'
        images[key] = body
        category_images = categories[category]
        item = category_images.setdefault(image_id, {
            'id': image_id, 'name': filename, 'split': split,
            'image_url': target.base_url + key, 'width': width, 'height': height,
            'boxes': [], 'class_counts': {},
        })
        item['boxes'].append({'label': category, 'x': float(x)*width, 'y': float(y)*height,
                              'width': float(box_width)*width, 'height': float(box_height)*height})
        item['class_counts'][category] = item['class_counts'].get(category, 0) + 1
    return categories, images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bucket', action='store_true', help='publish to configured WEB_BUCKET instead of data/web')
    args = parser.parse_args()
    if args.bucket and not os.environ.get('WEB_BUCKET'):
        parser.error('--bucket requires WEB_BUCKET and the R2 settings')
    target = BucketTarget(os.environ['WEB_BUCKET'], prefix='dataset-examples/frames/') if args.bucket else LocalTarget()
    with connect() as conn:
        rows = conn.execute('''
            SELECT i.image_id, i.filename, i.split, i.image_sha256, b.image_bytes,
                   i.width, i.height, c.food_category, f.x, f.y, f.width, f.height
            FROM gold.fact_food_annotation f
            JOIN gold.dim_annotated_image i ON i.image_id = f.image_id
            JOIN bronze.annotated_images b ON b.image_id = i.image_id
            JOIN gold.dim_food_category c ON c.food_category_key = f.food_category_key
            ORDER BY c.food_category, i.image_id, f.box_number
        ''').fetchall()
        category_names = [r[0] for r in conn.execute('SELECT food_category FROM gold.dim_food_category').fetchall()]
    categories, images = build_examples(rows, target)
    uploaded = 0
    for key, body in images.items():
        if not target.exists(key):
            target.put(key, body, 'image/jpeg')
            uploaded += 1
    for category in category_names:
        results = list(categories[category].values())
        slug = category.replace(' ', '-')
        target.put(f'dataset-examples/categories/{slug}.json', to_json({
            'class': category, 'source': 'human_annotation', 'total': len(results), 'results': results,
        }), 'application/json')
    print(f'Published {len(images)} annotated images ({uploaded} new) and {len(rows)} boxes in {len(category_names)} categories')


if __name__ == '__main__':
    main()
