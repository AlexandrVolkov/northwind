"""C98. Exercise original selection callbacks and paired clicks."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class SelectionWrk(unittest.TestCase):
    def test_all_templates(self):
        import selection_wrk as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), {
            (): 81, (0xd1,): 18, (0x111,): 12, (0xcd,): 9, (0x1bb, 0xd1): 2, (0xd9, 0x5d): 1})
        self.assertEqual(audit.repeated(game), {(): 195, (0x6a73, 0xd182, 0xa4a9)*2: 174})

    def test_controls(self):
        import selection_wrk as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        original = audit.machine
        for site, before, after, error in [
            (0x2a89, 0x64, 0x65, 'Unexpected service'),
            (0x4ae6, 4, 1, 'Unexpected selection'),
            (0x4add, 8, 2, 'Unexpected selection'),
        ]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, error):
                    audit.repeated(game)

    def test_widget_frames(self):
        import selection_wrk as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        events, widgets = audit.repeated(game, frame=True)
        self.assertEqual(events, {(): 195, (0x6a73, 0xd182, 0xa4a9)*2: 174})
        self.assertEqual(widgets, {0xe559: 3690, 0xe561: 10872, 0x5af6: 1392, 0x5b55: 1392, 0x6562: 216})
        original = audit.machine

        def skip_widgets(path):
            cpu = original(path)
            self.assertEqual(cpu.mem_read(audit.BASE+0x4570, 1), b'\xe8')
            cpu.mem_write(audit.BASE+0x4570, b'\x90'*5)
            return cpu

        with patch.object(audit, 'machine', skip_widgets):
            changed, skipped = audit.repeated(game, frame=True)
            self.assertEqual(changed, events)
            self.assertFalse(skipped)
