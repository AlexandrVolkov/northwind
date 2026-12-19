"""C99. Corpse allocation at the exact effect pool boundary."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class CorpseCapacity(unittest.TestCase):
    def test_orders(self):
        import json
        import corpse_capacity as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/corpse-capacity.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.prepare_effects
        for site, before, after in [(0x9753,255,254), (0x974d,222,195),
                                    (0x97b7,34,35)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'prepare_effects', altered):
                self.assertNotEqual(audit.generate(game), expected)
