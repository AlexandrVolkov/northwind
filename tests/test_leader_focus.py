"""C98. Space focus boundaries."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class LeaderFocus(unittest.TestCase):
    def test_focus(self):
        import json
        import leader_focus as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/leader-focus.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.machine
        for site, before, after in [(0x4979, 40, 41), (0x49fc, 57, 58), (0x4a19, 5, 4),
                                    (0x4af9, 4, 5), (0x6eb8, 72, 71), (0x6a9f, 1, 0)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                self.assertNotEqual(audit.generate(game), expected)
