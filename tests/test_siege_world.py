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

    def test_aims(self):
        aims = json.loads((ROOT / "tests/fixtures/siege-aims.json").read_text())
        towers = {r["map"]: r["actors"][2]["ref"] for r in ASSAULT}
        self.assertEqual([r[0] for r in aims if r[1:3] == [31, 0x9A1B]], [2, 7, 9])
        for start, end in zip(aims[::2], aims[1::2], strict=True):
            self.assertEqual([start[2], end[2]], [0x9A1B, 0x9A8D])
            self.assertEqual(start[:2] + start[3:6], end[:2] + end[3:6])
            self.assertEqual([(i + 1) % 256 for i in start[8:]], end[8:])
            if start[1] == 31:
                self.assertEqual(start[3], towers[start[0]])

    def test_arrows(self):
        from siege_arrows import compare

        native = json.loads((ROOT / "tests/fixtures/siege-arrows.json").read_text())
        port = json.loads((ROOT / "tests/fixtures/siege-arrows-port-9de8ec88.json").read_text())
        for rows in (native, port):
            self.assertEqual([min(r[1] for r in rows if r[0] == m) for m in (2, 7, 9)], [31] * 3)
        self.assertFalse(compare(native, list(reversed(native))))
        self.assertTrue(compare(native, native + native[:1]))
        self.assertEqual(
            compare(native, port),
            {
                2: (31, [(1205, 1410, 3840, 2370)], [(1198, 1416, 2295, 3840)]),
                7: (31, [(661, 2948, 3840, 3030)], [(661, 2948, 3840, 2880)]),
                9: (31, [(2965, 1346, 3840, 2460)], [(2957, 1352, 2040, 3840)]),
            },
        )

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

        aims = []
        arrows = []
        paths = []
        for row, step in zip(ASSAULT, [63, 75, 67], strict=True):
            hits = []
            self.assertEqual(
                capture(
                    Path(os.environ["NORTHWIND_GAME"]),
                    row["map"],
                    assault=True,
                    hits=hits,
                    paths=paths,
                    arrows=arrows,
                    aims=aims,
                ),
                row,
            )
            self.assertEqual(next(hit for hit in hits if hit[3] == 1), [row["map"], step, 3, 1, 50, 49])
        self.assertEqual(aims, json.loads((ROOT / "tests/fixtures/siege-aims.json").read_text()))
        self.assertEqual(arrows, json.loads((ROOT / "tests/fixtures/siege-arrows.json").read_text()))
        self.assertEqual(paths, json.loads((ROOT / "tests/fixtures/siege-paths.json").read_text()))
        for row in ROWS:
            self.assertEqual(capture(Path(os.environ["NORTHWIND_GAME"]), row["map"]), row)
