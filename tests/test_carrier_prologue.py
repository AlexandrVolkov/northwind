"""C103 native fixture reproduction and branch-sensitive sabotage."""
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class CarrierPrologueFixtureTests(unittest.TestCase):
    def test_boundary_matrix_is_present(self):
        fixture = json.loads((ROOT / 'tests/fixtures/carrier-prologue.json').read_text())
        self.assertEqual(len(fixture['cases']), 2304)
        for variant in range(4):
            inputs = {(c['hp'], c['cargo'], c['flags']) for c in fixture['cases'] if c['variant'] == variant}
            for hp in [0, 1, 0x7f, 0x80, 0xff]:
                for cargo in [0, 1, 0x7f, 0x80, 0xff]:
                    for flags in [0, 0x80, 0xff]:
                        self.assertIn((hp, cargo, flags), inputs)

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_native_and_sabotage(self):
        import verify_carrier_prologue as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT / 'tests/fixtures/carrier-prologue.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        # Each mutation is valid x86 and must finish at the same boundary: crashes do not count.
        changes = [
            ('ARMY__02.WRK', 0x94c, 0x7e, 0x76),  # signed health -> unsigned
            ('ARMY__02.WRK', 0x94c, 0x7e, 0x7c),  # <= 0 -> < 0
            ('ARMY__02.WRK', 0x952, 0x75, 0x74),  # cargo test inverted
            ('ARMY__02.WRK', 0x9c7, 0x58, 0x60),  # timber's replacement order
            ('ARMY__02.WRK', 0xa3b, 0x7e, 0x76),
            ('ARMY__02.WRK', 0xa41, 0x75, 0x74),
            ('ARMY__02.WRK', 0xa9e, 0x0a, 0x0b),  # returned template
            ('ARMY__02.WRK', 0xaba, 0x26, 0x1a),  # ore drop effect -> timber
            ('ARMY__02.WRK', 0xa30, 0x7f, 0xff),  # redraw must clear bit 80h
            ('ARMY__01.WRK', 0xb97, 0x7e, 0x76),
            ('ARMY__01.WRK', 0xc08, 0x1b, 0x1c),
            ('ARMY__01.WRK', 0xc64, 0x7e, 0x76),
            ('ARMY__01.WRK', 0xc6a, 0x75, 0x74),
            ('ARMY__01.WRK', 0xcb3, 0x0f, 0x0a),
            ('ARMY__01.WRK', 0xccf, 0x1c, 0x1b),
            ('ARMY__01.WRK', 0xccb, 0, 1),  # cleared cargo must be zero before effect
        ]
        for change in changes:
            with self.subTest(module=change[0], offset=hex(change[1])):
                oracle = audit.CarrierPrologueOracle(game, change)
                mismatches = 0
                for c in expected['cases']:
                    output = oracle.execute(c)
                    mismatches += hashlib.sha256(output).hexdigest()[:10] != c['sha256_prefix']
                self.assertGreater(mismatches, 0)


if __name__ == '__main__':
    unittest.main()
