"""C77. The record filter, destination field and row spacing must all matter."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class OrderWidgetAudit(unittest.TestCase):
    def test_queue(self):
        import order_widget_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), (480, 672, 768))
        original = audit.machine
        for site, old, new in [(0x5991, 128, 129), (0x59b2, 18, 19), (0x59b8, 20, 21)]:
            def changed(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1), bytes([old]))
                cpu.mem_write(audit.BASE+site, bytes([new]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', changed):
                with self.assertRaisesRegex(ValueError, 'Order queue mismatch'):
                    audit.check(game)
