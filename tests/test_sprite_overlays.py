import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
FIXTURE = ROOT/'tests/fixtures/sprite-overlays.json'


class OverlayChecks(unittest.TestCase):
    def test_dispatch(self):
        rows = json.loads(FIXTURE.read_bytes())
        self.assertEqual(len(rows), 416)
        self.assertEqual(sum(r[1] for r in rows), 294)
        self.assertEqual(sum(r[2] for r in rows), 88)
        self.assertIn((2, 0), {(r[1], r[2]) for r in rows})
        self.assertTrue(any(r[1] and r[2] for r in rows))

    @unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
    def test_x86(self):
        import make_overlay_oracle as oracle
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads(FIXTURE.read_bytes())
        self.assertEqual(oracle.generate(game), expected)
        machine = oracle.machine

        def wrong_health_color(path):
            cpu = machine(path)
            address = oracle.BASE + 0x1dd33
            self.assertEqual(cpu.mem_read(address, 1), b'\xfe')
            cpu.mem_write(address, b'\xfd')
            return cpu

        with patch.object(oracle, 'machine', wrong_health_color):
            altered = oracle.generate(game)
        changed = [(row, calls) for (row, calls, _, digest, _), other in zip(expected, altered, strict=True)
                   if digest != other[3]]
        self.assertTrue(changed)
        self.assertTrue(all(calls and 0 < row[5] <= row[6] // 4 for row, calls in changed))
