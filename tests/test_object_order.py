"""C98. Mutate object targeting, group orders and cancellation."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ObjectOrder(unittest.TestCase):
    def test_movement(self):
        self.check_cases(True, [(0x4d77,29,30), (0x4db3,5,4), (0x4db6,5,4),
                                (0x4dd0,34,35), (0x513a,5,4), (0x513d,5,4),
                                (0x5157,50,51), (0x1f649,9,8), (0x1f64d,1,0)])

    def test_orders(self):
        self.check_cases(False, [(0x52db,16,32), (0x52e5,2,3), (0x5351,150,149),
                                    (0x5368,7,3), (0x53bc,16,32), (0x540d,15,255),
                                    (0x5410,4,3), (0x548f,7,3)])

    def check_cases(self, movement, mutations):
        import json
        import object_order as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        name = 'movement-order.json' if movement else 'object-order.json'
        expected = json.loads((ROOT/'tests/fixtures'/name).read_text())
        self.assertEqual(audit.generate(game, movement), expected)
        original = audit.machine
        for site, before, after in mutations:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game, movement), expected)
