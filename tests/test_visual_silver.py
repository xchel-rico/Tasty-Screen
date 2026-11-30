import argparse
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from pipeline import visual_silver as visual


class FakeImage:
    size = (100, 80)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def convert(self, mode):
        return self


class FakeDetector:
    def __init__(self, **kwargs):
        self.settings = kwargs

    def predict(self, image, threshold):
        return types.SimpleNamespace(xyxy=[[1.0, 2.0, 20.0, 30.0]], class_id=[1], confidence=[0.9])


class VisualSilverTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.image = self.root / 'data/bronze/images/clip/frame.jpg'
        self.image.parent.mkdir(parents=True)
        self.image.write_bytes(b'fake frame')
        self.weights = self.root / 'vision/models/weights.pt'
        self.weights.parent.mkdir(parents=True)
        self.weights.write_bytes(b'fake checkpoint')
        self.manifest = self.root / 'frames.json'
        self.manifest.write_text(json.dumps([{'path': 'data/bronze/images/clip/frame.jpg',
                                              'clip_link': 'clip-1', 'frame_time_sec': 1.5}]))
        self.mapping = self.root / 'classes.json'
        self.mapping.write_text(json.dumps({'1': {'original_label': 'hot drink', 'food_category': 'hot drink'}}))
        self.args = argparse.Namespace(batch='test_1', confidence=0.5, resolution=None,
                                       manifest=str(self.manifest), class_map=str(self.mapping),
                                       class_id_offset=None, variant='RFDETRBase')
        for name, value in [('ROOT', self.root), ('IMAGE_ROOT', self.root / 'data/bronze/images'), ('WEIGHTS', self.weights)]:
            p = patch.object(visual, name, value)
            p.start()
            self.addCleanup(p.stop)
        pil = types.ModuleType('PIL')
        pil.Image = types.SimpleNamespace(open=lambda path: FakeImage())
        pil.ImageOps = types.SimpleNamespace(exif_transpose=lambda image: image)
        self.modules = patch.dict(sys.modules, {'PIL': pil, 'rfdetr': types.SimpleNamespace(RFDETRBase=FakeDetector)})
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def test_inference_writes_raw_and_normalized_silver(self):
        visual.process(self.args)
        raw = json.loads((self.root / 'data/bronze/detections/test_1.json').read_text())
        silver = json.loads((self.root / 'data/silver/visual_detections/test_1.json').read_text())
        self.assertEqual(raw['frames'][0]['detections'][0]['class_id'], 1)
        detection = silver['clips'][0]['frames'][0]['detections'][0]
        self.assertEqual(detection['food_category'], 'hot drink')
        self.assertEqual(detection['bbox_xyxy'], [1, 2, 20, 30])
        self.assertEqual(silver['clips'][0]['frames'][0]['frame_time_sec'], 1.5)
        self.assertEqual(silver['model']['weights_sha256'], visual.sha256(self.weights))
        with self.assertRaisesRegex(ValueError, 'already exists'):
            visual.process(self.args)

    def test_unknown_class_preserves_raw_and_blocks_silver(self):
        self.mapping.write_text(json.dumps({'2': {'original_label': 'other', 'food_category': 'other food'}}))
        with self.assertRaisesRegex(ValueError, 'no class mapping'):
            visual.process(self.args)
        self.assertTrue((self.root / 'data/bronze/detections/test_1.json').exists())
        self.assertFalse((self.root / 'data/silver/visual_detections/test_1.json').exists())

    def test_unique_output_id_preserves_batch_identity(self):
        self.args.output_id = 'test_1_retry'
        visual.process(self.args)
        path = self.root / 'data/silver/visual_detections/test_1_retry.json'
        self.assertEqual(json.loads(path.read_text())['batch_id'], 'test_1')

    def test_empty_frame_is_preserved(self):
        result = {'model': {}, 'batch_id': 'b', 'frames': [{'path': 'x', 'clip_link': 'clip',
                  'frame_time_sec': 0, 'image_sha256': 'abc', 'width': 5, 'height': 5, 'detections': []}]}
        silver = visual.silver_records(result, {'0': {'original_label': 'pizza', 'food_category': 'pizza'}})
        self.assertEqual(silver['clips'][0]['frames'][0]['detections'], [])

    def test_invalid_bounding_box_is_rejected(self):
        raw = {'model': {}, 'batch_id': 'b', 'frames': [{'path': 'x', 'clip_link': 'clip',
               'frame_time_sec': 0, 'image_sha256': 'abc', 'width': 10, 'height': 10,
               'detections': [{'class_id': 0, 'confidence': 0.9, 'bbox_xyxy': [0, 0, 11, 4]}]}]}
        with self.assertRaisesRegex(ValueError, 'outside'):
            visual.silver_records(raw, {'0': {'original_label': 'pizza', 'food_category': 'pizza'}})

    def test_noncanonical_and_duplicate_paths_are_rejected(self):
        frames = json.loads(self.manifest.read_text())
        with self.assertRaisesRegex(ValueError, 'duplicate frame'):
            visual.validate_frames(frames + frames)
        frames[0]['path'] = 'data/bronze/images/clip/../clip/frame.jpg'
        with self.assertRaisesRegex(ValueError, 'canonical'):
            visual.validate_frames(frames)

    def test_ordered_classes_default_to_zero_id_offset(self):
        classes = [{'original_label': 'pizza', 'food_category': 'pizza'}]
        self.assertEqual(visual.make_mapping(classes, None)['0']['food_category'], 'pizza')
        self.assertEqual(visual.make_mapping(classes, 1)['1']['food_category'], 'pizza')
        self.assertEqual(visual.make_mapping(classes, 0)['0']['food_category'], 'pizza')


if __name__ == '__main__':
    unittest.main()
