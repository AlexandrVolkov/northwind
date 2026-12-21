import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class HordeOreCycleTests(unittest.TestCase):
    def test_fixture_length(self):
        f = json.loads((ROOT / 'tests/fixtures/horde-ore-cycle.json').read_text())
        self.assertEqual(len(f['cases']), 12)
        self.assertEqual(sum(len(c['frames']) for c in f['cases']), 2880)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_horde_ore_cycle as a
        game = Path(os.environ['NORTHWIND_GAME'])
        fixture = json.loads((ROOT / 'tests/fixtures/horde-ore-cycle.json').read_text())
        self.assertEqual(a.generate(game), fixture)
        for change in [('WRK', 0xa99, 0x1f, 0x3f), ('WRK', 0xc39, 0x13, 0x1f),
                       ('LE:1', 0x8229, 0x2e, 0x2f), ('LE:1', 0x872b, 8, 0),
                       ('LE:1', 0xae43, 7, 3), ('LE:1', 0xae51, 0x48, 0x49)]:
            with self.subTest(module=change[0], offset=hex(change[1])):
                actual = a.generate(game, change)
                self.assertTrue(any(x['frames'] != y['frames'] for x, y in zip(actual['cases'], fixture['cases'])))
