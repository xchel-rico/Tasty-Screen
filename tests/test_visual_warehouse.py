"""Visual warehouse regression; run only in a new disposable test database."""
import os
import subprocess
import sys
import unittest

import psycopg
from psycopg.types.json import Jsonb


def run(*args):
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise AssertionError(f'{args}:\n{result.stdout}\n{result.stderr}')


class VisualWarehouseTest(unittest.TestCase):
    def test_category_episodes_and_empty_frames(self):
        if os.environ.get('TASTY_TEST_ALLOW_MUTATIONS') != '1' or not os.environ.get('PGDATABASE', '').startswith('tasty_ingestion_test_'):
            self.skipTest('requires a disposable tasty_ingestion_test_* database')
        with psycopg.connect() as conn:
            occupied = conn.execute("SELECT 1 FROM pg_namespace WHERE nspname IN ('bronze','silver','gold')").fetchone()
            if occupied:
                raise RuntimeError('test database must be empty')
        batch = 'sample_2026-11-01'
        for module in ('ingest_usda', 'ingest_cinepile'):
            run(sys.executable, '-m', 'pipeline.' + module, '--mode', 'sample', '--batch', batch)
        build = ('dbt', 'build', '--project-dir', 'dbt', '--profiles-dir', 'dbt')
        run(*build)
        with psycopg.connect() as conn:
            clip = conn.execute('SELECT clip_link FROM gold.dim_scene ORDER BY clip_link LIMIT 1').fetchone()[0]
            model = {'name': 'RF-DETR', 'version': 'test-model', 'confidence_threshold': 0.4}
            def frame(t, scores):
                return {'path': f'frame_{t}.jpg', 'frame_time_sec': t, 'image_sha256': 'a' * 64,
                        'detections': [{'food_category': 'fruit', 'confidence': score} for score in scores]}
            frames = [frame(0, [.7, .8]), frame(2, [.6]), frame(10, [.9]), frame(12, [])]
            doc = {'model': model, 'clips': [{'clip_link': clip, 'frames': frames}]}
            conn.execute('INSERT INTO bronze.visual_batches (batch_id, raw_output, silver_output) VALUES (%s,%s,%s)',
                         (batch, Jsonb({}), Jsonb(doc)))
        run(*build)
        with psycopg.connect() as conn:
            result = conn.execute("""SELECT f.canonical_food_name, r.occurrence_count, r.avg_confidence,
                                           r.max_confidence, r.first_seen_sec, s.n_frames_sampled
                FROM gold.fact_food_reference r JOIN gold.dim_food f USING (food_key)
                JOIN gold.dim_scene s USING (scene_key) WHERE r.reference_type='VISUAL'""").fetchall()
        self.assertEqual(len(result), 1)
        self.assertEqual(tuple(map(str, result[0])), ('Visual category: fruit', '2', '0.767', '0.900', '0', '4'))


if __name__ == '__main__':
    unittest.main()
