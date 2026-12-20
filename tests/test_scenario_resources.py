"""C101. Resource files, real filesize/lock helpers and disappearing files."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ScenarioResources(unittest.TestCase):
    def test_loader(self):
        import scenario_resources as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/scenario-resources.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x3b24,0x68,0x69),(0x3b41,0x90,0x91),
                (0x3ba0,0x31,0x35),(0x3bfc,0x35,0x31),(0x3707,16,15),(0x14cdd,16,15)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site,1)[0],before)
                cpu.mem_write(audit.BASE+site,bytes([after]))
                return cpu
            with self.subTest(site=site),patch.object(audit,'machine',altered):
                self.assertNotEqual(audit.generate(game),expected)
