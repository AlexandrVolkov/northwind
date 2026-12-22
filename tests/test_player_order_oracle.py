"""The orders of the buttons in the middle of a walk: the scenario of the machine code repeats the fixture; a broken order changes it."""
import json
import os
from pathlib import Path
import sys
import unittest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
GAME = Path(os.environ.get('NORTHWIND_GAME', '/tmp/game/Program_Executable_Files'))


@unittest.skipUnless((GAME / 'NORWIND.EXE').exists(), 'NORTHWIND_GAME not present')
class PlayerOrderOracleTests(unittest.TestCase):
    def test_machine_code_repeats_the_fixture(self):
        import make_player_order_oracle as oracle
        fixture = json.loads(oracle.FIXTURE.read_text())
        for case, (name, start, foe, orders) in zip(fixture['cases'], oracle.SCENARIOS, strict=True):
            self.assertEqual(case['name'], name)
            self.assertEqual(case['ticks'], oracle.scenario(GAME, start, foe, orders), name)

    def test_another_order_byte_is_noticed(self):
        import make_player_order_oracle as oracle
        fixture = json.loads(oracle.FIXTURE.read_text())
        name, start, foe, orders = oracle.SCENARIOS[0]
        broken = [(t, 0x48 if code == 0x40 else code, *((44, 44) if code == 0x40 else ())) for t, code, *_ in orders]
        self.assertNotEqual(fixture['cases'][0]['ticks'], oracle.scenario(GAME, start, foe, broken))


if __name__ == '__main__':
    unittest.main()
