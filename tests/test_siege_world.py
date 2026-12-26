import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
ROWS = json.loads((ROOT / "tests/fixtures/siege-world.json").read_text())


ASSAULT = json.loads((ROOT / "tests/fixtures/siege-assault.json").read_text())


class SiegeWorldTests(unittest.TestCase):
    def test_lifetimes(self):
        self.assertEqual([r["map"] for r in ROWS], [2, 7, 9])
        for r in ROWS + ASSAULT:
            self.assertEqual(r["relations"], [2, 2])
            self.assertEqual(len(r["frames"]), 30)
            self.assertEqual([a["k"] for a in r["actors"]], [2, 14, 13, 0, 0, 1, 1, 16])
            self.assertEqual(len(set(a["ref"] for a in r["actors"])), 8)
            for step, frame in enumerate(r["frames"], 1):
                for raw, end in zip(frame, r["detached"], strict=True):
                    self.assertEqual(raw is None, end is not None and end <= 50 * step)
            for step, i, offset, old, new, pc in r["events"]:
                self.assertTrue(0 < step <= 1500)
                self.assertTrue(r["detached"][i] is None or step <= r["detached"][i])
                self.assertNotEqual(pc, "0xa81e")
                self.assertNotEqual(old, new)

    def test_gate_orders(self):
        for base, row, first in zip(ROWS, ASSAULT, [63, 75, 67], strict=True):
            self.assertEqual(base["actors"], row["actors"])
            self.assertEqual(base["rng"], row["rng"])
            expected = [bytearray.fromhex(raw) for raw in base["loaded"]]
            for raw in expected[3:]:
                raw[20] = raw[20] & 7 | 0x50
                raw[28:32] = row["actors"][1]["ref"].to_bytes(4, "little")
            self.assertEqual(row["loaded"], [raw.hex() for raw in expected])
            hit = next(e for e in row["events"] if e[1:3] == [1, 25])
            self.assertEqual(hit, [first, 1, 25, 50, 49, "0xbffe"])

    def test_paths(self):
        from siege_paths import first_moves

        paths = json.loads((ROOT / "tests/fixtures/siege-paths.json").read_text())
        self.assertFalse(first_moves(paths, paths))
        port = json.loads((ROOT / "tests/fixtures/siege-paths-port-9de8ec88.json").read_text())
        self.assertEqual(
            first_moves(paths, port),
            {
                (2, 5): (43, [1264, 1520], [1262, 1520]),
                (7, 4): (33, [784, 3024], [784, 3022]),
                (9, 4): (33, [3086, 1424], [3088, 1424]),
            },
        )
        with self.assertRaises(ValueError):
            first_moves(paths[:-1], paths[:-1])
        for row, frame in zip(ASSAULT, paths[49::50], strict=True):
            self.assertEqual(
                frame["xy"],
                [
                    [int.from_bytes(bytes.fromhex(raw)[i : i + 4], "little") for i in (4, 8)] if raw else None
                    for raw in row["frames"][0][3:]
                ],
            )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "requires original game")
    def test_native(self):
        from siege_world import capture

        paths = []
        for row, step in zip(ASSAULT, [63, 75, 67], strict=True):
            hits = []
            self.assertEqual(
                capture(Path(os.environ["NORTHWIND_GAME"]), row["map"], assault=True, hits=hits, paths=paths),
                row,
            )
            self.assertEqual(next(hit for hit in hits if hit[3] == 1), [row["map"], step, 3, 1, 50, 49])
        self.assertEqual(paths, json.loads((ROOT / "tests/fixtures/siege-paths.json").read_text()))
        for row in ROWS:
            self.assertEqual(capture(Path(os.environ["NORTHWIND_GAME"]), row["map"]), row)
