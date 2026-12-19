"""C98. Enter selection through 4A2C."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ViewportSelection(unittest.TestCase):
    def test_selection(self):
        import json
        import viewport_selection as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/viewport-selection.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x4a33, 28, 29), (0x4a5b, 13, 12), (0x4a5c, 13, 12),
                                    (0xb6da, 12, 4), (0xb6e3, 0, 1), (0x20096, 255, 254),
                                    (0x2067f, 118, 117), (0x20695, 116, 117),
                                    (0x206c1, 5, 4), (0x4bfa, 15, 14)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_previous_selection(self):
        import json
        import viewport_selection as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/viewport-panels.json').read_text())
        self.assertEqual(audit.generate(game, panels=True), expected)
        original = audit.machine
        for site, message in [(0x6aed, None), (0x6af7, 'Panel flags'), (0x6afe, 'Panel flags')]:
            def changed(path):
                cpu = original(path)
                value = cpu.mem_read(audit.BASE+site, 1)[0]
                self.assertEqual(value, 0 if site == 0x6aed else 1)
                cpu.mem_write(audit.BASE+site, bytes([value ^ 1]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', changed):
                if message:
                    with self.assertRaisesRegex(ValueError, message):
                        audit.generate(game, panels=True)
                else:
                    self.assertNotEqual(audit.generate(game, panels=True), expected)
