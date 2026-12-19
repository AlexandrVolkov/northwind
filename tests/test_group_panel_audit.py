"""C77. Verify group queue placement and two independent native mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class GroupPanelAudit(unittest.TestCase):
    def test_nested_initializers(self):
        import group_panel_audit as audit
        game = Path(os.environ["NORTHWIND_GAME"])
        for entry in (0x5eeb, 0x6137):
            self.assertEqual(audit.check(game, entry), 412)
        original = audit.machine

        def wrong_count(path):
            cpu = original(path)
            address = audit.BASE+0x5a7c
            self.assertEqual(cpu.mem_read(address, 1), bytes([22]))
            cpu.mem_write(address, bytes([21]))
            return cpu

        with patch.object(audit, "machine", wrong_count):
            with self.assertRaisesRegex(ValueError, "Queue mismatch"):
                audit.check(game, 0x5eeb)

    def test_rows(self):
        import group_panel_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), 360)
        original = audit.machine
        for site, old, new in [(0x5a7e, 27, 26), (0x5ad8, 50, 49)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1), bytes([old]))
                cpu.mem_write(audit.BASE+site, bytes([new]))
                return cpu

            with patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, 'Queue mismatch'):
                    audit.check(game)
