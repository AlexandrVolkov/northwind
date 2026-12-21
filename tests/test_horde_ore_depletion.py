import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class HordeOreDepletionTests(unittest.TestCase):
    def test_scenario_coverage(self):
        fixture = json.loads((ROOT / 'tests/fixtures/horde-ore-depletion.json').read_text())
        self.assertEqual(len(fixture['cases']), 6)
        self.assertEqual({r['case']['stock'] for r in fixture['cases']}, {1, 2048, 2148})
        for row in fixture['cases']:
            c, final = row['case'], row['final']
            self.assertEqual(len(row['frames']), 300)
            self.assertEqual(final['stock'], 0)
            self.assertLess(final['health'], 100)
            self.assertGreater(final['approaches'], 0)
            self.assertGreater(final['handoffs'], 0)
            self.assertEqual(final['asides'], 1)
            marks = sum((cell >> 16) & 255 == c['cargo'] for cell in final['cells'])
            self.assertEqual(marks, 4 if c['stock'] == 1 else 3)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_horde_ore_depletion as a
        game = Path(os.environ['NORTHWIND_GAME'])
        fixture = json.loads((ROOT / 'tests/fixtures/horde-ore-depletion.json').read_text())
        self.assertEqual(a.generate(game), fixture)
        # Valid branch/bit/arithmetic changes. Emulator failures are test failures.
        for at, old, new in [(0x8fd4, 0x75, 0x74), (0x9001, 0x40, 0x20),
                             (0xb4b2, 0x64, 0x63), (0xb4bc, 0x0b, 0x0a),
                             (0xb4fa, 0x4e, 0x46), (0xb4ff, 0x4e, 0x46)]:
            with self.subTest(offset=hex(at)):
                changed = a.generate(game, ('LE:1', at, old, new))
                self.assertTrue(any(x['frames'] != y['frames'] for x, y in zip(fixture['cases'], changed['cases'])))
