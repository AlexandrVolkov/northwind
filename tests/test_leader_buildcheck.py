"""C104: complete AF07, native castle hook, edge and fog mutations."""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class LeaderBuildCheckTests(unittest.TestCase):
    def test_map_coverage(self):
        fixture = json.loads((ROOT / 'tests/fixtures/leader-buildcheck.json').read_text())
        self.assertEqual(len(fixture['cases']), 512)
        self.assertEqual(len({c['scenario'] for c in fixture['cases']}), 16)
        self.assertEqual({c['owner'] for c in fixture['cases']}, set(range(8)))
        self.assertTrue(any(c['width'] != c['height'] for c in fixture['cases']))
        for c in fixture['cases']:
            self.assertEqual(c['point'][0] % 32, 0)
            self.assertEqual(c['point'][1] % 32, 16)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_leader_buildcheck as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT / 'tests/fixtures/leader-buildcheck.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        changes = [
            ('LE:1', 0xafcd, 0x75, 0x74),  # invert fog acceptance
            ('LE:1', 0xafc8, 1, 2),        # use the next participant's fog bit
            ('LE:1', 0xaf83, 0x74, 0x75),  # invert WRK AH=4 decision
            ('LE:1', 0xad8f, 0x87, 0x83),  # reject the last valid footprint column
            ('LE:1', 0xad97, 0x87, 0x83),  # reject the last valid footprint row
            ('DAT', 2 + 2 * 171 + 3, 4, 2),
            ('DAT', 2 + 2 * 171 + 4, 3, 1),
            ('DAT', 2 + 2 * 171 + 0x4e, 255, 8),  # castle must bypass range scan
            ('DAT', 2 + 2 * 171 + 0x58, 10, 0),   # forbid dry land
            ('DAT', 2 + 2 * 171 + 0x5a, 0, 10),   # allow water
        ]
        for change in changes:
            with self.subTest(module=change[0], offset=hex(change[1])):
                oracle = audit.LeaderBuildCheckOracle(game, change)
                mismatches = sum(hashlib.sha256(oracle.execute(c)).hexdigest()[:10] != c['sha256_prefix'] for c in expected['cases'])
                self.assertGreater(mismatches, 0)


if __name__ == '__main__':
    unittest.main()
