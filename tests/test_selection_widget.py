"""C77. Queue cleanup, participant portrait and exact health thresholds."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class SelectionWidget(unittest.TestCase):
    def test_selection(self):
        import selection_widget_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), (32, 552, 552, 7056))
        original = audit.machine
        for site, old, new in [(0xdf77, 0xc3, 0), (0x574c, 15, 14), (0x5761, 195, 194),
                               (0x63e1, 0x77, 0x73), (0x63e9, 0x77, 0x73)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1), bytes([old]))
                cpu.mem_write(audit.BASE+site, bytes([new]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, 'Panel mismatch'):
                    audit.check(game)
