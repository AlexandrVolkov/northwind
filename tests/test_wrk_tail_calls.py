import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class WrkTailCallTests(unittest.TestCase):
    def test_fixture_inputs(self):
        f = json.loads((ROOT / 'tests/fixtures/wrk-tail-calls.json').read_text())
        self.assertEqual(len(f['cases']), 384)
        self.assertEqual({c['request'] for c in f['cases']}, set(range(8)))
        self.assertEqual([v['tail'] for v in f['variants']], [0xb01, 0xbcb, 0xc98])

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_wrk_tail_calls as a
        game = Path(os.environ['NORTHWIND_GAME'])
        fixture = json.loads((ROOT / 'tests/fixtures/wrk-tail-calls.json').read_text())
        self.assertEqual(a.generate(game), fixture)
        for tail in [0xb01, 0xbcb, 0xc98]:
            for change in [(tail, 0x64, 0x3e), (tail + 4, 0xe9, 0xf1)]:
                with self.subTest(offset=hex(change[0])):
                    oracle = a.WrkTailOracle(game, change)
                    differences = sum(hashlib.sha256(oracle.execute(c)).hexdigest()[:10] != c['sha256_prefix'] for c in fixture['cases'])
                    self.assertGreater(differences, 0)
