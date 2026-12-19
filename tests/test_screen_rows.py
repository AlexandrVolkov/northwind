"""C77. Mutations of the LE:3 row-table writer and both readers."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ScreenRows(unittest.TestCase):
    def test_relocated_table(self):
        import screen_rows_audit as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), 960)
        original = audit.machine
        for site, before, after, error in [
            (0x14d47, 'e001', 'df01', 'Row offset mismatch'),
            (0x14d4e, '8002', '7f02', 'Row offset mismatch'),
            (0x18717, '03f0', '9090', 'Frame mismatch at 186F7'),
            (0x19478, '03f8', '9090', 'Frame mismatch at 19465'),
        ]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 2), bytes.fromhex(before))
                cpu.mem_write(audit.BASE+site, bytes.fromhex(after))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, error):
                    audit.check(game)
