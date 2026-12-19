"""C98. Item orders: cursor, inventory limit and callback arguments."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ItemOrder(unittest.TestCase):
    def test_hover(self):
        self.check_cases(True, [(0x4895,2,1), (0x48eb,4,0), (0x48f3,12,11),
                                (0x48f7,193,201), (0x490d,193,201), (0x6849,128,64)])

    def test_orders(self):
        self.check_cases(False, [(0x5603,8,4), (0x561d,5,4), (0x5620,5,4),
                                    (0x5649,132,133), (0x56a6,8,4), (0x56c3,8,4),
                                    (0x1251c,20,19), (0x12539,15,16), (0x1253c,16,15),
                                    (0x1253f,17,18)])

    def check_cases(self, hover, mutations):
        import json
        import item_order as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        name = 'item-hover.json' if hover else 'item-order.json'
        expected = json.loads((ROOT/'tests/fixtures'/name).read_text())
        self.assertEqual(audit.generate(game, hover), expected)
        original = audit.machine
        for site, before, after in mutations:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game, hover), expected)
