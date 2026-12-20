"""C99. Region snapshot with living objects and victory boundary mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class RegionOutcome(unittest.TestCase):
    def test_orders(self):
        import json
        import region_outcome as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/region-outcome.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x1ecce,126,124), (0x1ecdc,126,124), (0x10dce,8,0),
                                    (0x10de7,5,4), (0x11128,7,6), (0x11142,207,208)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_expanded(self):
        import json
        import region_outcome as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/region-outcome-expanded.json').read_text())
        self.assertEqual(audit.generate(game, True), expected)
        original = audit.machine
        def wrong_link(path):
            cpu = original(path)
            self.assertEqual(cpu.mem_read(audit.BASE+0x1ecec,1)[0],16)
            cpu.mem_write(audit.BASE+0x1ecec,bytes([20]))
            return cpu
        with patch.object(audit,'machine',wrong_link), self.assertRaises(ValueError):
            audit.generate(game, True)
        for site, before, after in [(0x10ca3,200,199),(0x10caf,199,200)]:
            def wrong_position(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site,1)[0],before)
                cpu.mem_write(audit.BASE+site,bytes([after]))
                return cpu
            with self.subTest(site=site),patch.object(audit,'machine',wrong_position):
                self.assertNotEqual(audit.generate(game,True),expected)
