import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class PlayerGroupOracleTests(unittest.TestCase):
    def test_fixture_coverage(self):
        f = json.loads((ROOT / 'tests/fixtures/player-group-oracle.json').read_text())
        self.assertEqual(len(f['cases']), 18)
        self.assertEqual({r['case']['count'] for r in f['cases']}, set(range(1, 7)))
        self.assertEqual({r['case']['layer'] for r in f['cases']}, {0, 1, 2})
        for row in f['cases']:
            self.assertEqual(len(row['frames']), 8)
            self.assertEqual([a['kind'] for a in row['case']['actions']], ['click', 'box', 'box', 'box', 'box', 'move', 'click', 'move'])

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import make_player_group_oracle as a
        game = Path(os.environ['NORTHWIND_GAME'])
        f = json.loads((ROOT / 'tests/fixtures/player-group-oracle.json').read_text())
        self.assertEqual(a.generate(game), f)
        for change in [(0x4b7f, 1, 2), (0x4e00, 0x80, 0x40), (0xb6da, 0x0c, 4)]:
            with self.subTest(offset=hex(change[0])):
                changed = a.generate(game, change)
                self.assertTrue(any(x['frames'] != y['frames'] for x,y in zip(f['cases'], changed['cases'])))
