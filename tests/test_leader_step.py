"""C99. Mutations along the complete WRK leader death step."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class LeaderStep(unittest.TestCase):
    def test_orders(self):
        import json
        import leader_step as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/leader-step.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.prepare
        for site, before, after in [(0x8229,46,45), (0x89fa,207,223), (0x95e5,244,245),
                                    (0xa51c,3,2), (0xa545,240,239), (0xa54d,7,3),
                                    (0xa568,1,2), (0xa56c,78,70)]:
            def altered(path):
                cpu, wrk = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu, wrk
            with self.subTest(site=site), patch.object(audit, 'prepare', altered):
                self.assertNotEqual(audit.generate(game), expected)

    def test_release(self):
        import json
        import leader_step as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/leader-release.json').read_text())
        self.assertEqual(audit.generate(game, True), expected)
        original = audit.prepare
        for site, before, after in [(0x98fe,249,245), (0xa573,1,2), (0xa5aa,78,70),
                                    (0xa5af,250,249)]:
            def altered(path):
                cpu, wrk = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu, wrk
            with self.subTest(site=site), patch.object(audit, 'prepare', altered):
                self.assertNotEqual(audit.generate(game, True), expected)
