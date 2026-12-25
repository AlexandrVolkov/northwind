import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
FIXTURE = json.loads((ROOT / 'tests/fixtures/new-unit-facing.json').read_text())


class NewUnitFacingTests(unittest.TestCase):
    def test_directions(self):
        for c in FIXTURE['created']:
            self.assertEqual(bytes.fromhex(c['record'])[0x25], 4 if (c['army'], c['template']) == (3, 32) else c['pushed'] & 7)
        self.assertEqual({(c['army'], c['producer']): bytes.fromhex(c['record'])[0x25] for c in FIXTURE['recruits']}, {(1, 2): 4, (1, 3): 4, (1, 6): 4, (1, 14): 4, (1, 18): 4, (2, 2): 3, (2, 3): 4, (2, 15): 4, (2, 22): 4})
        self.assertEqual([(c['template'], c['tops'], c['record'][28:30], bytes.fromhex(c['record'])[0x25]) for c in FIXTURE['stories']], [(k, [0x434c], '13', 4) for k in (19, 20, 21)])   # nothing pushed: the return address of the walk
        for c in FIXTURE['discharges']: self.assertEqual((c['record'][28:30], bytes.fromhex(c['record'])[0x25]), ('03', c['direction'] + 4 & 7))
        for c in FIXTURE['crews']: self.assertEqual(bytes.fromhex(c['record'])[0x25], c['direction'] + 4 & 7)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_new_unit_facing as v
        game = Path(os.environ['NORTHWIND_GAME']); self.assertEqual(v.generate(game), FIXTURE)
        for change in [(0xa85d, 0x04), (0xa98d, 0x71), (0x894f, 0x05), (0xae43, 3), (0xae4d, 0x4b)]:   # EBP + 8, DAT[70], + 4, & 7, DAT[4A]
            with self.subTest(offset=hex(change[0])): self.assertNotEqual(v.generate(game, change), FIXTURE)
