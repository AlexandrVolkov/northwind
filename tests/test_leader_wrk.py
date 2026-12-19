"""C99. Mutations in the leader WRK continuation, 8A54 and 4473."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class LeaderWrk(unittest.TestCase):
    def test_orders(self):
        import json
        import leader_wrk as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/leader-wrk.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x8a5c,5,4), (0x8a5f,5,4), (0x8a6b,22,21),
                                    (0x8a78,255,254), (0x448e,114,113), (0x44a5,255,254),
                                    (0x44bb,255,254)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)
        for site, before, after in [(0x1172,127,119), (0x1178,128,64), (0x117a,117,116)]:
            with self.subTest(wrk=site):
                raw = bytearray((game/'ARMY__02.WRK').read_bytes())
                self.assertEqual(raw[site], before)
                raw[site] = after
                self.assertNotEqual(audit.generate(game, bytes(raw)), expected)
