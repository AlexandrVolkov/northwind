"""C98. Attack eligibility, confirmation messages and order writes."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class AttackOrder(unittest.TestCase):
    def test_orders(self):
        import json
        import attack_order as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/attack-order.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        mutations = [(0x4e75,8,4), (0x4e9e,27,26), (0x4ec6,3,1),
                                    (0x4f01,2,3), (0x4f13,147,146), (0x4f31,5,6),
                                    (0x4f85,5,6), (0x4f92,128,64), (0x4fa9,7,3)]
        self.check_mutations(audit, game, expected, mutations, False)

    def test_context(self):
        import json
        import attack_order as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/context-order.json').read_text())
        self.assertEqual(audit.generate(game, True), expected)
        mutations = [(0x4c4e,10,2), (0x4c8b,1,0), (0x4c94,88,80), (0x4cbb,72,80),
                     (0x4ceb,96,80), (0x4d13,88,80), (0x4d3a,80,72)]
        self.check_mutations(audit, game, expected, mutations, True)

    def test_right_button_pair(self):
        import json
        import attack_order as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/right-click.json').read_text())
        self.assertEqual(audit.generate(game, raw=True), expected)
        mutations = [(0x11571,16,15), (0x11578,16,15), (0x48f3,12,11),
                     (0x4986,13,5), (0x49a3,4,8), (0x6849,128,64)]
        self.check_mutations(audit, game, expected, mutations, True, True)

    def check_mutations(self, audit, game, expected, mutations, context, raw=False):
        original = audit.machine
        for site, before, after in mutations:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game, context, raw), expected)
