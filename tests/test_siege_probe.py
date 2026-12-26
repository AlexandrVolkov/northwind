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
        fixed = [f"TRACE {m} 31 {i} {j} aim {x} {y} {a} {b} 8" for m, ((x, y, a, b, i, j), _) in diff.items()]
        self.assertFalse(compare(fixed))
        for index in (3, 4, 8, 9):
            parts = fixed[0].split()
            parts[index] = str(int(parts[index]) + 1)
            self.assertTrue(compare([" ".join(parts), *fixed[1:]]))
        with self.assertRaises(ValueError):
            compare(lines[:-1])

    def test_damage_sources(self):
        import json

        fixtures = ROOT / "tests/fixtures"
        rows = json.loads((fixtures / "siege-assault-port-9de8ec88.json").read_text())
        traces = [line.split() for line in (fixtures / "siege-hits-1041.txt").read_text().splitlines()]
        for row, step, source, victim, damage in zip(
            rows, (38, 29, 27), (None, 65689, 131176), (5, 3, 3), (4, 5, 5), strict=True
        ):
            self.assertIn([step, victim, 25, 10, 10 - damage], row["events"])
            entries = [t[5:] for t in traces if t[1:3] == [str(row["map"]), str(step)]]
            if source is None:
                self.assertEqual(entries[0][:2], ["arrow", str(row["ids"][victim])])
            else:
                self.assertEqual(
                    entries[0][:5],
                    ["strike", str(source), str({7: 1, 9: 2}[row["map"]]), "0", str(row["ids"][victim])],
                )
                self.assertEqual(entries[1], ["hit", "3", "0", "5", "5", "StrikeEffect"])

    def test_self_hits(self):
        from siege_gate_check import self_hits

        lines = (ROOT / "tests/fixtures/siege-gate-1041.txt").read_text().splitlines()
        markers = ["TRACE 2 31 223 1 tower 1048578 1048581", "C# siege-world: PASS (77 checks)"]
        self.assertEqual(self_hits(lines + markers), [987, 1049, 1111, 1113, 1175])
        self.assertFalse(self_hits([line.replace("True","False") for line in lines] + markers))
        with self.assertRaises(ValueError):
            self_hits(lines)
