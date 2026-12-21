import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class PhantomAppearanceTests(unittest.TestCase):
    def test_fixture_inputs(self):
        f = json.loads((ROOT / 'tests/fixtures/phantom-appearance.json').read_text())
        self.assertEqual(len(f['cases']), 768)
        self.assertEqual({c['template'] for c in f['cases']}, {3, 32})
        self.assertEqual({c['owner'] for c in f['cases']}, set(range(8)))
        self.assertEqual({c['previous'] for c in f['cases']}, {0, 7, 0xf8, 0xff})

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_phantom_appearance as a
        game = Path(os.environ['NORTHWIND_GAME'])
        f = json.loads((ROOT / 'tests/fixtures/phantom-appearance.json').read_text())
        self.assertEqual(a.generate(game), f)
        for change in [(0xae43, 7, 3), (0xae47, 0xf8, 0xf0), (0xae4a, 0x25, 0x24),
                       (0xae4d, 0x4a, 0x4b), (0xae51, 0x48, 0x49), (0xae55, 1, 3)]:
            with self.subTest(offset=hex(change[0])):
                oracle = a.AppearanceOracle(game, change)
                differences = sum(hashlib.sha256(oracle.execute(c)).hexdigest()[:10] != c['sha256_prefix'] for c in f['cases'])
                self.assertGreater(differences, 0)
