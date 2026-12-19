"""C98. Placement handler mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class PointOrder(unittest.TestCase):
    def test_orders(self):
        import json
        import point_order as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/point-order.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x5013,1,2), (0x5055,8,4), (0x507e,128,64),
                                    (0x509c,41,42), (0x50c0,7,3), (0x50d0,1,2), (0x50dd,16,32),
                                    (0x558b,10,9), (0x5393,7,6), (0x525b,5,4), (0x5266,5,4),
                                    (0x525e,50,51), (0x5269,51,50)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)
