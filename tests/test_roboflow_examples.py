import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from pipeline.ingest_roboflow import jpeg_size, read_export
from pipeline.publish_annotated_examples import build_examples


JPEG = bytes.fromhex('ffd8 ffc0 000b 08 0064 00c8 01 011100 ffd9')
CONFIG = b"nc: 1\nnames: ['pizza']\nroboflow:\n  workspace: team\n  project: food\n  version: 6\n"


class RoboflowExamplesTest(unittest.TestCase):
    def make_export(self, labels, extra=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name) / 'data.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('data.yaml', CONFIG)
            archive.writestr('train/images/example.jpg', JPEG)
            archive.writestr('train/labels/example.txt', labels)
            if extra:
                archive.writestr(extra, 'bad')
        return path

    def test_import_preserves_image_dimensions_and_yolo_coordinates(self):
        dataset, names, rows, extracted = read_export(self.make_export('0 0.5 0.25 0.2 0.1\n'))
        self.assertEqual(dataset, 'team/food/6')
        self.assertEqual(names, ['pizza'])
        self.assertEqual(jpeg_size(JPEG), (200, 100))
        row = rows[0]
        self.assertEqual(row[5:8], (JPEG, 200, 100))
        box = row[8].obj[0]
        self.assertEqual(box, {'label': 'pizza', 'x': .5, 'y': .25, 'width': .2, 'height': .1})
        self.assertIn('train/labels/example.txt', extracted)

    def test_rejects_invalid_boxes_and_unexpected_paths(self):
        with self.assertRaises(ValueError):
            read_export(self.make_export('0 0.1 0.5 0.5 0.2\n'))
        with self.assertRaises(ValueError):
            read_export(self.make_export('', '../outside'))

    def test_website_export_converts_to_pixel_centres_and_deduplicates(self):
        class Target:
            base_url = 'https://example.test/'
        digest = hashlib.sha256(JPEG).hexdigest()
        row = ('id', 'example.jpg', 'train', digest, JPEG, 200, 100, 'pizza', .5, .25, .2, .1)
        categories, images = build_examples([row, row], Target())
        self.assertEqual(len(images), 1)
        image = categories['pizza']['id']
        self.assertEqual(image['boxes'][0], {'label': 'pizza', 'x': 100, 'y': 25, 'width': 40, 'height': 10})
        self.assertEqual(image['class_counts']['pizza'], 2)
        with self.assertRaises(ValueError):
            build_examples([row[:3] + ('incorrect',) + row[4:]], Target())


if __name__ == '__main__':
    unittest.main()
