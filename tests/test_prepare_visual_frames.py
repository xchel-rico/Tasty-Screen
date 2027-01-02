"""Exercise batch preparation without network access or external binaries."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pipeline import prepare_visual_frames as prep
from pipeline import visual_silver


class PrepareVisualFramesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.root_patch = patch.object(prep, 'ROOT', self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        self.which_patch = patch.object(prep.shutil, 'which', return_value='/usr/bin/tool')
        self.which_patch.start()
        self.addCleanup(self.which_patch.stop)
        self.link = 'https://youtube.com/watch?v=abcdefghijk'
        self.batch = 'sample_2026-11-24'
        self.manifest = self.root / 'data/bronze/frame_manifests' / (self.batch + '.json')

    def commands(self, command, **kwargs):
        if command[1:3] == ['-m', 'yt_dlp']:
            Path(command[command.index('-o') + 1].replace('%(ext)s', 'mp4')).write_bytes(b'video')
        elif command[0] == 'ffprobe':
            return subprocess.CompletedProcess(command, 0, stdout='20.0\n', stderr='')
        elif command[0] == 'ffmpeg':
            pattern = command[-1]
            for i in (1, 2):
                Path(pattern.replace('%04d', f'{i:04d}')).write_bytes(b'image')
        return subprocess.CompletedProcess(command, 0, stdout='', stderr='')

    def test_extract_manifest_and_retry(self):
        with patch.object(prep.subprocess, 'run', side_effect=self.commands) as run:
            prep.prepare([self.link, self.link], 'sample', self.batch)
            self.assertEqual(run.call_count, 3)
            frames = json.loads(self.manifest.read_text())
            self.assertEqual([f['frame_time_sec'] for f in frames], [0, 2])
            self.assertTrue(all(f['clip_link'] == self.link and (self.root / f['path']).is_file() for f in frames))
            with patch.object(visual_silver, 'ROOT', self.root), patch.object(visual_silver, 'IMAGE_ROOT', self.root / 'data/bronze/images'):
                visual_silver.validate_frames(frames)
            self.assertFalse(list(self.root.rglob('*.mp4')))
            prep.prepare([self.link], 'sample', self.batch)
            self.assertEqual(run.call_count, 3)
            self.assertEqual(json.loads(self.manifest.read_text()), frames)

    def test_partial_failure_and_total_failure(self):
        bad = 'https://youtube.com/watch?v=12345678901'
        def extract(link, dest):
            if link == bad:
                raise subprocess.CalledProcessError(1, 'download', stderr='unavailable')
            dest.mkdir(parents=True)
            (dest / 'abcdefghijk_0000.jpg').write_bytes(b'image')
        with patch.object(prep, 'extract_clip', side_effect=extract):
            prep.prepare([bad, self.link], 'sample', self.batch)
            self.assertEqual([f['clip_link'] for f in json.loads(self.manifest.read_text())], [self.link])
            original = self.manifest.read_text()
            with self.assertRaisesRegex(RuntimeError, 'No frames extracted'):
                prep.prepare([bad], 'sample', self.batch)
            self.assertEqual(self.manifest.read_text(), original)

    def test_empty_batch_clears_old_manifest(self):
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_text('[]')
        prep.prepare([], 'sample', self.batch)
        self.assertFalse(self.manifest.exists())

    def test_failed_extraction_leaves_no_completed_directory(self):
        destination = self.root / 'images' / 'clip'
        def fail(command, **kwargs):
            if command[1:3] == ['-m', 'yt_dlp']:
                Path(command[command.index('-o') + 1].replace('%(ext)s', 'mp4')).write_bytes(b'video')
                return subprocess.CompletedProcess(command, 0, stdout='', stderr='')
            raise subprocess.CalledProcessError(1, command, stderr='bad video')
        with patch.object(prep.subprocess, 'run', side_effect=fail):
            with self.assertRaises(subprocess.CalledProcessError):
                prep.extract_clip(self.link, destination)
        self.assertFalse(destination.exists())
        self.assertEqual(list(destination.parent.iterdir()), [])

    def test_invalid_urls_and_batch(self):
        for url in ('https://evil.example/watch?v=abcdefghijk', 'https://youtube.com/watch?v=../../bad'):
            with self.assertRaises(ValueError):
                prep.video_id(url)
        with self.assertRaises(ValueError):
            prep.prepare([], 'sample', 'sample_../../bad')


if __name__ == '__main__':
    unittest.main()
