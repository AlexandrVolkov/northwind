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
        original = audit.machine
        for site, before, after in [(0x4e75,8,4), (0x4e9e,27,26), (0x4ec6,3,1),
                                    (0x4f01,2,3), (0x4f13,147,146), (0x4f31,5,6),
                                    (0x4f85,5,6), (0x4f92,128,64), (0x4fa9,7,3)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)
