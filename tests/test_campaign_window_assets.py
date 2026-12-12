"""Keep the shipped C40 pixels and metrics in sync with the verified DOS render."""
import hashlib
import json
from pathlib import Path
import unittest

from PIL import Image

ASSETS = Path(__file__).resolve().parents[1]/'assets/imported/interface'


class CampaignWindowTests(unittest.TestCase):
    def test_window_assets(self):
        manifest = json.loads((ASSETS/'campaign_window.json').read_text(encoding='utf-8'))
        icons, font = manifest['resources'], manifest['font']
        self.assertEqual(icons['ids'], [0x137, 0x138, 0x139])
        self.assertEqual(icons['cell'], [32, 16])
        self.assertEqual(manifest['palette'], 'COLOR1.PAL')
        for entry, size, digest in [
            (icons, (96, 16), '3ffa908ba19de33153f0930a52e08a426a7529f4e459ff304ee7376d4a6c0c6b'),
            (font, (464, 864), '5a7f426ea624bcdf16ab2a692a5b67c146c3ea4f5f4f6f8ab2ec71ae86949f30')
        ]:
            path = ASSETS/entry['atlas']
            self.assertTrue(path.with_suffix('.png.import').is_file())
            with Image.open(path) as atlas:
                self.assertEqual(atlas.size, size)
                self.assertEqual(hashlib.sha256(atlas.convert('RGBA').tobytes()).hexdigest(), digest)
        metrics = font['by_code']
        self.assertEqual(len(metrics), 256)
        self.assertEqual(metrics[0xb0:0xe0], metrics[0x80:0xb0])
        self.assertEqual((font['newline'], font['color_prefix'], font['end']), (13, 126, 255))
        self.assertEqual((font['line_step'], font['advance_extra']), (18, 1))
        packed = json.dumps(metrics, separators=(',', ':')).encode()
        self.assertEqual(hashlib.sha256(packed).hexdigest(),
                         'e36fa8896cf08bc5bf033e7e4a9a6aebb5a1960201665f2a11e96141bd3cc8b2')
