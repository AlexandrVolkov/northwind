"""C101. Full map/segment loading and silent short reads."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ScenarioTerrain(unittest.TestCase):
    def test_loader(self):
        import scenario_terrain as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/scenario-terrain.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x381a,25,24),(0x3824,21,17),(0x385f,21,20),
                (0x3869,9,8),(0x38cd,3,2),(0x38dc,7,6),(0x38f6,0xe2,0xde)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site,1)[0],before)
                cpu.mem_write(audit.BASE+site,bytes([after]))
                return cpu
            with self.subTest(site=site),patch.object(audit,'machine',altered):
                self.assertNotEqual(audit.generate(game),expected)
