"""C167 visual aliases must resolve to existing native art in every direction."""
import json
import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from legend_pictures import ROOT, make

class LegendPicturesTests(unittest.TestCase):
    def test_reproducible_and_complete_native_regions(self):
        result = make()
        self.assertEqual(json.loads((ROOT / 'data/remake_legend_pictures.json').read_text()), result)
        frames = json.loads((ROOT / 'assets/imported/battle_frames.json').read_text())['frames']
        source = {f['frame'] for f in frames if f['template_file'] == result['picture_file'] and f['template_index'] == result['picture_template']}
        self.assertEqual([f[0] for f in result['frames']], list(range(230, 374)))
        self.assertTrue(all(alias in source for _, alias in result['frames']))
        # Each native direction has its own warrior direction, including attack poses.
        for direction in range(8):
            walk = result['frames'][direction * 11:(direction + 1) * 11]
            attack = result['frames'][88 + direction * 7:88 + (direction + 1) * 7]
            self.assertEqual([n for _, n in walk], list(range(286 + direction * 11, 286 + (direction + 1) * 11)))
            self.assertTrue(all(374 + direction * 8 <= n < 374 + (direction + 1) * 8 for _, n in attack))
