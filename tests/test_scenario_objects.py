"""C101. Real map object loading, short reads, partial failures and mutations."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ScenarioObjects(unittest.TestCase):
    def test_loader(self):
        import scenario_objects as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/scenario-objects.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x2e37, 4, 3), (0x2efc, 22, 23),
                (0x2f30, 20, 19), (0x2f44, 20, 19), (0x2f58, 20, 19),
                (0x2f6c, 16, 15), (0x2fae, 0, 1), (0x2feb, 0, 255),
                (0x304b, 16, 15)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)
