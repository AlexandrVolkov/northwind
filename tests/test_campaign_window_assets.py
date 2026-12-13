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


class ShiftedFontTests(unittest.TestCase):
    def test_label_shift_atlas(self):
        """6BA3 adds [1F10] to every non-zero index: the labels of the map marks (1B2E5, F9h) use the exported shifted atlas of the same glyph boxes."""
        manifest = json.loads((ASSETS/'campaign_window.json').read_text(encoding='utf-8'))
        name = manifest['font']['shifted']['249']
        self.assertTrue((ASSETS/name).with_suffix('.png.import').is_file())
        with Image.open(ASSETS/name) as shifted, Image.open(ASSETS/manifest['font']['atlas']) as base:
            self.assertEqual(shifted.size, base.size)
            alpha = lambda im: bytes(p[3] for p in im.convert('RGBA').getdata())
            self.assertEqual(alpha(shifted), alpha(base))
            self.assertNotEqual(shifted.convert('RGBA').tobytes(), base.convert('RGBA').tobytes())
            self.assertEqual(hashlib.sha256(shifted.convert('RGBA').tobytes()).hexdigest(), '98f2364da79406abb737e3f430439f94335e248b4d6a66b2f8e85ff55b286c59')
