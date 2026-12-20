"""C101. Plane allocation and the original byte-sized MUL."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'),'needs original GAME directory')
class ScenarioPlanes(unittest.TestCase):
    def test_allocator(self):
        import scenario_planes as audit
        game=Path(os.environ['NORTHWIND_GAME'])
        expected=json.loads((ROOT/'tests/fixtures/scenario-planes.json').read_text())
        self.assertEqual(audit.generate(game),expected)
        original=audit.machine
        for site,before,after in [(0x4212,0xf6,0xf7),(0x421a,0x85,0x45),
                (0x4226,0x80,0x81),(0x4241,0xca,0xcb),(0x4255,0xce,0xcf),(0x426a,0xda,0xdb)]:
            def altered(path):
                cpu=original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site,1)[0],before)
                cpu.mem_write(audit.BASE+site,bytes([after]))
                return cpu
            with self.subTest(site=site),patch.object(audit,'machine',altered):
                self.assertNotEqual(audit.generate(game),expected)
