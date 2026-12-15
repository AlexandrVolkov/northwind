import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
DATA = json.loads((ROOT/'data/palettes.json').read_text())


class PaletteTests(unittest.TestCase):
    def test_maps(self):
        self.assertEqual(len(DATA['tables']), 18)
        self.assertEqual(sum(map(len, DATA['owners'].values())), 97)
        for name, row in DATA['tables'].items():
            if name.endswith('.PAL'):
                rgb = bytes.fromhex(''.join(row['rgb6']))
                self.assertEqual(len(rgb), 768)
                self.assertLess(max(rgb), 64)
            elif name.startswith('COLOR_'):
                self.assertEqual(len(bytes.fromhex(row['tail_f0'])), 16)
            else:
                self.assertEqual([len(bytes.fromhex(s)) for s in row['index_rows']], [256]*32)
        shade = bytes.fromhex(DATA['tables']['FADE_COL.TAB']['index_rows'][8])
        self.assertEqual(sum(i != c for i, c in enumerate(shade)), 79)

    @unittest.skipUnless(os.getenv('NORTHWIND_GAME'), 'original files required')
    def test_original(self):
        from palette_source import export
        self.assertEqual(export(Path(os.environ['NORTHWIND_GAME'])), DATA)
