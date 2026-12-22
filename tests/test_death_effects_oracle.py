"""B14: tests/fixtures/death-effects.json is what NORWIND.EXE gives (tools/make_death_effects_oracle.py); its C# replay is the mode death-effects."""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
FIXTURE = ROOT / 'tests/fixtures/death-effects.json'


class DeathEffects(unittest.TestCase):
    def test_coverage(self):
        cases = json.loads(FIXTURE.read_text())['cases']
        kinds = {(c['army'], c['type']) for c in cases}
        self.assertEqual(kinds, {(3, 6), (3, 9), (3, 10), (3, 11), (3, 12), (1, 1), (2, 1), (3, 15), (5, 0), (3, 1)})
        self.assertTrue(all(c['most'] >= 3 for c in cases if c['type'] in (6, 9, 10, 11, 12)))

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_original(self):
        import make_death_effects_oracle as oracle
        self.assertEqual(oracle.generate(Path(os.environ['NORTHWIND_GAME'])), json.loads(FIXTURE.read_text()))


if __name__ == '__main__':
    unittest.main()
