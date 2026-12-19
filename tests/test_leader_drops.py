"""C99. Mutations of the death drop path in 12546 and 12588."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class LeaderDrops(unittest.TestCase):
    def test_orders(self):
        import json
        import leader_drops as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/leader-drops.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.prepare
        for site, before, after in [(0x1256a,119,118), (0x12576,5,4), (0x12579,5,4),
                                    (0x1257c,16,15), (0x1257f,16,15), (0x12586,255,0),
                                    (0x125bb,116,117), (0x125c8,20,19)]:
            def altered(path):
                cpu, wrk = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu, wrk
            with self.subTest(site=site), patch.object(audit, 'prepare', altered):
                self.assertNotEqual(audit.generate(game), expected)
