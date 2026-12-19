"""C99. Corpse decay, pause and effect dispatch mutations."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class CorpseDecay(unittest.TestCase):
    def test_orders(self):
        import json
        import corpse_decay as audit
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/corpse-decay.json').read_text())
        self.assertEqual(audit.generate(game), expected)
        original = audit.prepare
        for site, before, after in [(0x96d3,0,1), (0x96e3,116,117)]:
            def altered(path):
                cpu, wrk = original(path)
                self.assertEqual(cpu.mem_read(audit.BASE+site, 1)[0], before)
                cpu.mem_write(audit.BASE+site, bytes([after]))
                return cpu, wrk
            with self.subTest(site=site), patch.object(audit, 'prepare', altered):
                self.assertNotEqual(audit.generate(game), expected)
        for site, before, after in [(0x16ac,24,25),(0x16b2,88,87),(0x16b9,4,3),
                                    (0x16c8,53,52),(0x16d3,3,4)]:
            def altered(path):
                cpu, wrk = original(path)
                self.assertEqual(cpu.mem_read(wrk+site,1)[0],before)
                cpu.mem_write(wrk+site,bytes([after]))
                return cpu, wrk
            with self.subTest(wrk=site),patch.object(audit,'prepare',altered):
                self.assertNotEqual(audit.generate(game),expected)
