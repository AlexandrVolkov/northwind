import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from siege_compare import compare, events


class SiegeCompareTests(unittest.TestCase):
    def test_same_step_and_slot_reuse(self):
        n = {"actors": [{"ref": i + 10} for i in range(8)], "detached": [None] * 7 + [3]}
        row = {
            "ids": list(range(20, 28)),
            "events": [[1, 7, 25, 5, 0], [1, 7, 25, 0, 240], [2, 7, 28, 0, 22], [3, 7, 25, 240, 1]],
        }
        self.assertEqual(events(row, n, 25), {(1, 7): (5, 240)})
        self.assertEqual(events(row, n, 28), {(2, 7): (0, "actor2")})

    def test_assault(self):
        port = json.loads((ROOT / "tests/fixtures/siege-assault-port-9de8ec88.json").read_text())
        rows = compare(port, assault=True)
        self.assertEqual([r["first"][0] for r in rows if r["offset"] == 25], [38, 29, 27])
        for row in port:
            for raw in row["loaded"][3:]:
                self.assertEqual(int.from_bytes(bytes.fromhex(raw)[28:32], "little"), row["ids"][1])
        self.assertEqual(
            [e for row in port for e in row["events"] if e[1:3] == [1, 25] and (e[3] == 50 or e[4] == 0)],
            [[63, 1, 25, 50, 49], [1175, 1, 25, 9, 0]],
        )

    def test_first_difference(self):
        for rev, expected in [
            ("aedbd25a", [75, 70, None, 63, 103, 217, 63, 71, 65]),
            ("9de8ec88", [75, 70, None, 63, 103, 67, 63, 102, 67]),
        ]:
            port = json.loads((ROOT / f"tests/fixtures/siege-port-{rev}.json").read_text())
            rows = compare(port)
            self.assertEqual(
                [r["first"][0] if r["first"] else None for r in rows if r["offset"] != 3], expected
            )
            self.assertTrue(all(not r["differences"] for r in rows if r["offset"] == 3))
