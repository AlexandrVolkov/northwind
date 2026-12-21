import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class MapEventOracleTests(unittest.TestCase):
    def test_mission_coverage(self):
        f = json.loads((ROOT / 'tests/fixtures/map-events-oracle.json').read_text())
        self.assertEqual([s['map'] for s in f['sources']], [2, 22, 6, 5])
        self.assertEqual({s['kind'] for s in f['sources']}, {'shackled', 'prison', 'orb'})
        self.assertEqual(len(f['cases']), 48)
        self.assertEqual(sum(len(r['frames']) for r in f['cases']), 1536)
        self.assertEqual(sum(r['removed'] for r in f['cases']), 44)
        self.assertEqual({r['child31'] for r in f['cases']}, {8, 20, 0xa5})

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_map_events as a
        game = Path(os.environ['NORTHWIND_GAME'])
        f = json.loads((ROOT / 'tests/fixtures/map-events-oracle.json').read_text())
        self.assertEqual(a.generate(game), f)
        for change in [(1, 0xfac, 0xfa, 0xfb), (1, 0xfcf, 8, 9), (1, 0x1008, 0xfa, 0xfb),
                       (1, 0x102b, 0x14, 0x13), (0, 0x233, 0x31, 0x30), (0, 0x291, 0xfa, 0xfb)]:
            with self.subTest(army=change[0], offset=hex(change[1])):
                changed = a.generate(game, change)
                self.assertTrue(any(x['frames'] != y['frames'] for x,y in zip(f['cases'], changed['cases'])))
