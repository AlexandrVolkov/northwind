"""C101. Real diagnostic-off message, aligned allocation and ambient reads."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioAmbient(unittest.TestCase):
    def test_loader(self):
        import scenario_ambient as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-ambient.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        original=audit.machine
        for site,before,after in [(0x14783,0x90,0x91),(0x1478c,0x92,0x93),
                (0x147a3,0,1),(0x14aeb,28,29),(0x14b28,0xf0,0xf8),
                (0x14b90,1,0),(0x147f9,0x90,0x91)]:
            def altered(path):
                cpu=original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site,1)[0],before)
                cpu.mem_write(audit.BASE+site,bytes([after]))
                return cpu
            with self.subTest(site=site),patch.object(audit,'machine',altered):
                self.assertNotEqual(audit.generate(game),expected)
