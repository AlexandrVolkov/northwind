"""C94. Frame, permission bit and construction path must refer to the same points."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


def load(name):
    return json.loads((ROOT/f'tests/fixtures/placement-{name}.json').read_bytes())


class PlacementPixels(unittest.TestCase):
    def test_visited_cells(self):
        rows = load('native')
        self.assertEqual(len(rows), 300)
        self.assertEqual(sum(len(r[1]) for r in rows), 1410)
        for spec, points, flag, *_ in rows:
            width, height, line, x, y, layer, policy = spec
            cell = (4 + (x >> 5), 4 + (y >> 5))
            self.assertTrue(points)
            for px, py, allowed in points:
                # The obstacle is at the cursor's cell. For multi-cell templates
                # the single placement is centred there, and every line uses 1x1.
                hit = (px >> 5, py >> 5) == cell
                self.assertEqual(bool(allowed), policy == 3 or (policy < 3 and not hit), spec)
            self.assertEqual(flag, min(point[2] for point in points))
        bypassed = [s for s, _, ok, *_ in rows if s[-1] == 2 and ok]
        self.assertEqual([sum(s[2] == kind for s in bypassed) for kind in (0, 1, 2)], [0, 3, 9])

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_fog_operand(self):
        import make_placement_pixels as oracle
        game = Path(os.environ['NORTHWIND_GAME'])
        baseline = load('native')
        self.assertEqual(oracle.generate(game), load('pixels'))
        self.assertEqual(oracle.generate(game, native=True), baseline)
        machine = oracle.machine

        def wrong_mask(path):
            cpu = machine(path)
            site = oracle.BASE + 0xafc8
            self.assertEqual(cpu.mem_read(site, 1), b'\x01')
            cpu.mem_write(site, b'\x02')
            return cpu

        with patch.object(oracle, 'machine', wrong_mask):
            changed = oracle.generate(game, native=True)
        affected = [r for r, other in zip(baseline, changed, strict=True) if r != other]
        self.assertEqual(len(affected), 48)
        self.assertTrue(all(r[0][-1] == 2 and r[2] == 0 for r in affected))
