import hashlib
import json
from pathlib import Path
import sys
import unittest

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
from campaign_leaders import map_one


class LeaderAssetsTests(unittest.TestCase):
    def test_marks_and_overlays(self):
        assets = ROOT/'assets/imported/campaign'
        manifest = json.loads((assets/'history_frames.json').read_bytes())
        self.assertEqual(manifest['map_one_candidates'], map_one())
        self.assertEqual([r['slot'] for r in map_one()], [0])
        self.assertEqual(len(manifest['groups']), 2)
        for group, size in zip(manifest['groups'], [(48, 16), (546, 546)]):
            with Image.open(assets/group['atlas']) as atlas:
                self.assertEqual(atlas.size, size)
                self.assertEqual(hashlib.sha256(atlas.convert('RGBA').tobytes()).hexdigest(),
                                 group['rgba_sha256'])
