"""C99. Detect allocator and ground item initializer mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class LeaderGround(unittest.TestCase):
    def test_orders(self):
        import json
        import leader_ground as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/leader-ground.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.prepare
        for site, before, after in [(0xa800,1,0), (0xa82c,3,2), (0xa832,4,5),
                                    (0xa835,8,9), (0xa838,13,12), (0xa83c,128,64)]:
            def altered(path):
                cpu, wrk = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu, wrk
            with self.subTest(site=site), patch.object(audit, 'prepare', altered):
                self.assertNotEqual(audit.generate(game), expected)
        for site, before, after in [(0x98,10,11), (0x9b,7,3), (0xa5,100,99)]:
            with self.subTest(wrk=site):
                raw = bytearray((game/'ARMY__00.WRK').read_bytes())
                self.assertEqual(raw[site], before)
                raw[site] = after
                self.assertNotEqual(audit.generate(game, bytes(raw)), expected)
