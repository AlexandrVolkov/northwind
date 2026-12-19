"""C98. Minimap hover oracle and mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class MinimapPointer(unittest.TestCase):
    def test_minimap(self):
        import json
        import minimap_pointer as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/minimap-pointer.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [
            (0x45a2, 42, 40),
            (0x462d, 32, 0),
            (0x463b, 0xfe, 0x84),
            (0x683f, 7, 6),
        ]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_orders(self):
        import json
        import minimap_orders as audit
        from verify_campaign_marks import BASE
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/minimap-orders.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x4695, 17, 19), (0x46d0, 10, 2),
                                    (0xa322, 7, 6), (0xa32f, 14, 13),
                                    (0xa383, 196, 195), (0x493e, 1, 0)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(BASE+site, 1)[0], before)
                cpu.mem_write(BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_targets(self):
        import json
        import minimap_targets as audit
        from verify_campaign_marks import BASE
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/minimap-targets.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x47c2, 8, 4), (0x47eb, 27, 26),
                                    (0x480b, 3, 2), (0xb87a, 3, 2),
                                    (0xb888, 27, 26), (0xb88d, 15, 14),
                                    (0xb892, 28, 29)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(BASE+site, 1)[0], before)
                cpu.mem_write(BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_sequence(self):
        import json
        from unittest.mock import patch
        import minimap_sequence as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/minimap-sequence.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x4588, 0x84, 0x85), (0x45fa, 0x5d, 0x76),
                                    (0x4840, 0x74, 0x75)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_frame(self):
        import json
        import minimap_sequence as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/minimap-frame.json').read_text())
        self.assertEqual(audit.generate(game, frame=True), expected)
        original = audit.machine
        for site, before, after in [(0x486f, b'\xa3', b'\xa1'),
                                    (0x4575, bytes.fromhex('e8f3020000'), b'\x90'*5),
                                    (0x457a, bytes.fromhex('e801000000'), b'\x90'*5)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, len(before)), before)
                cpu.mem_write(audit.BASE+site, after)
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game, frame=True), expected)
