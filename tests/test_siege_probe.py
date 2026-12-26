from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from siege_aim_check import compare


class SiegeProbeTests(unittest.TestCase):
    def test_aim(self):
        lines = (ROOT / "tests/fixtures/siege-aims-1041.txt").read_text().splitlines()
        diff = compare(lines)
        self.assertEqual(set(diff), {2, 7, 9})
        self.assertEqual(diff[7][0][-2:], [175, 16])
        self.assertEqual(diff[7][1][-2:], [179, 16])
        fixed = [f"TRACE {m} 31 {i} {j} aim {x} {y} {a} {b} 8" for m, ((x,y,a,b,i,j), _) in diff.items()]
        self.assertFalse(compare(fixed))
        for index in (3, 4, 8, 9):
            parts = fixed[0].split()
            parts[index] = str(int(parts[index]) + 1)
            self.assertTrue(compare([" ".join(parts), *fixed[1:]]))
        with self.assertRaises(ValueError):
            compare(lines[:-1])
