"""C98. Repeated click negative and positive controls."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class RepeatedSelection(unittest.TestCase):
    def test_clicks(self):
        import json
        import repeated_selection as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/repeated-selection.json').read_text())
        self.assertEqual(audit.check(game), expected)
        original = audit.machine
        for site, before, after in [(0x4add, 8, 2), (0x4a8e, 3, 1), (0x1154f, 75, 74)]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                if site == 0x4a8e:
                    self.assertNotEqual(audit.check(game), expected)
                else:
                    with self.assertRaisesRegex(ValueError, "Selection|Unexpected selection"):
                        audit.check(game)
