import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class CaptureOrderTests(unittest.TestCase):
    def test_fixture_coverage(self):
        f = json.loads((ROOT / 'tests/fixtures/order-capture.json').read_text())
        self.assertEqual(len(f['cases']), 400)
        self.assertEqual({c['group'] for c in f['cases']}, {0, 1, 37, 50, 255})
        self.assertEqual({c['scheme'] for c in f['cases']}, set(range(5)))

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_order_capture as a
        game = Path(os.environ['NORTHWIND_GAME'])
        fixture = json.loads((ROOT / 'tests/fixtures/order-capture.json').read_text())
        self.assertEqual(a.generate(game), fixture)
        mutations = [(0x1fb9e, 4, 5), (0x1fba7, 15, 14), (0x1fbab, 5, 10), (0x1fbaf, 0, 1),
                     (0x2023f, 1, 2), (0x20244, 0x52, 0x51), (0x5368, 7, 0xff), (0x5351, 0x96, 0x80)]
        for change in mutations:
            with self.subTest(offset=hex(change[0])):
                oracle = a.CaptureOracle(game, change)
                differences = sum(hashlib.sha256(oracle.execute(c)).hexdigest()[:10] != c['sha256_prefix'] for c in fixture['cases'])
                self.assertGreater(differences, 0)
