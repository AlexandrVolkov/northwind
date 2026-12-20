"""C101. Settlement allocator boundaries and operand mutations."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ScenarioSettlements(unittest.TestCase):
    def test_allocator(self):
        import scenario_settlements as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/scenario-settlements.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x1e4f3, 0xc6, 0xc7), (0x1e4f8, 0x35, 0x34),
                (0x1e500, 0xc8, 0xc9), (0x1e51f, 0xbe, 0xbf),
                (0x1e526, 0xc0, 0xc1), (0x1e533, 0xba, 0xb6)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu
            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)
