"""C77. Participant pointer and squad dispatch mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class ParticipantPointer(unittest.TestCase):
    def test_dispatch(self):
        import participant_pointer as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertEqual(audit.check(game), 350)
        original = audit.machine
        for site, before, after, error in [
            (0x4544, 0x35, 0x34, 'Participant pointer 4543'),
            (0x11957, 0x35, 0x34, 'Participant pointer 11956'),
            (0x1e816, 245, 244, 'Participant context'),
            (0x20244, 82, 81, 'Squad branch'),
            (0x2024b, 0xdb, 0xe4, 'Squad branch'),
            (0x4781, 128, 127, 'Squad record'),
            (0x1f46c, 14, 15, "Squad move 4761"),
            (0x4e00, 128, 127, "Squad move 4DE0"),
        ]:
            def altered(path):
                cpu = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu

            with self.subTest(site=site), patch.object(audit, 'machine', altered):
                with self.assertRaisesRegex(ValueError, error):
                    audit.check(game)
