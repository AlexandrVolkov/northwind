"""C77. Queue size, prepending order and direction flag are independently observable."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class WidgetQueue(unittest.TestCase):
    def test_fixed_sources(self):
        import widget_queue_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), (720, 360))
        original = audit.machine
        for site, old, new, error in [
            (0xdf8a, 30, 29, 'Queue mismatch'),
            (0xdf9f, 0x75, 0x74, 'Queue mismatch'),
            (0xdfc6, 0xfc, 0x90, 'Bad return'),
        ]:
            def changed(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1), bytes([old]))
                cpu.mem_write(audit.BASE+site, bytes([new]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', changed):
                with self.assertRaisesRegex(ValueError, error):
                    audit.check(game)
