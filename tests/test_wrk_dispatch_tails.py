import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class WrkDispatchTailTests(unittest.TestCase):
    def test_fixture_inputs(self):
        f = json.loads((ROOT / 'tests/fixtures/wrk-dispatch-tails.json').read_text())
        self.assertEqual(len(f['cases']), 1280)
        self.assertEqual(len(f['variants']), 10)
        for variant in range(10):
            cs = [c for c in f['cases'] if c['variant'] == variant]
            self.assertEqual(len(cs), 128)
            self.assertEqual({c['request'] for c in cs}, set(range(8)))

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_wrk_dispatch_tails as a
        game = Path(os.environ['NORTHWIND_GAME'])
        fixture = json.loads((ROOT / 'tests/fixtures/wrk-dispatch-tails.json').read_text())
        self.assertEqual(a.generate(game), fixture)
        for variant, (army, _, tail, _) in enumerate(a.VARIANTS):
            for at, old, new in [(tail, 0x64, 0x3e), (tail + 4, 0xe9, 0xf1)]:
                with self.subTest(army=army, offset=hex(at)):
                    oracle = a.DispatchTailOracle(game, (army, at, old, new))
                    cs = [c for c in fixture['cases'] if c['variant'] == variant]
                    differences = sum(hashlib.sha256(oracle.execute(c)).hexdigest()[:10] != c['sha256_prefix'] for c in cs)
                    self.assertEqual(differences, len(cs))
