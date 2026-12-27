import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
TOWNS = "gang", "town", "city", "village"
PART = 600  # the whole run takes minutes; the tool writes it


class PlayerMapsTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/player-maps.json").read_text())
        self.rows = {(r["map"], r["scene"]): r for r in self.fixture["rows"]}

    def test_coverage(self):
        self.assertEqual(set(self.rows), {(m, s) for m in range(2, 10) for s in ("stand", "attack", "army", "squads", "leave")} | {(3, "ore")} | {(10, s) for s in ("cave", "road", "road-igor", "road-erik", "fall", "slain")} | {(1, s) for s in TOWNS})
        for row in self.rows.values():
            self.assertEqual(len(row["rng"]), row["updates"] * 6)
            self.assertEqual(len(row["digests"]), (row["updates"] + ("half" in row) * (self.fixture["digest_every"] - 1)) // self.fixture["digest_every"])
            if row["scene"] in TOWNS:
                self.assertEqual(len(row["stores"]), len(row["digests"]))
                self.assertLessEqual({"box", "wood", "ore", "halt", "march"} if row["scene"] == "gang" else {"build", "hire", "repair", "pull"}, {o[1] for o in row["orders"]})
                continue
            if row["scene"] == "leave":  # on the map 5 the leader is drawn into a fight and does not come to the border
                self.assertEqual(row.get("half"), None if row["map"] == 5 else True)
            if "peace" in row:  # the way to the exit of the map 10: the first frame of the last update wins
                self.assertEqual((row["updates"], row["half"]), (576, True))
            if row["scene"] == "squads":
                self.assertLessEqual({"box", "march", "halt", "strike"}, {o[1] for o in row["orders"]})
            self.assertIn(15 if row["scene"] == "ore" else 20, [a["k"] for a in row["actors"]])  # the horde's worker, the leader

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_player_maps as v

        for (mission, scene), row in self.rows.items():
            with self.subTest(map=mission, scene=scene):
                got = v.trace(Path(os.environ["NORTHWIND_GAME"]), mission, scene, PART)
                self.assertEqual(got["actors"], row["actors"])
                self.assertEqual(got["rng"], row["rng"][: PART * 6])
                if "orders" in row:
                    self.assertEqual(got.get("orders", []), [o for o in row["orders"] if o[0] <= PART])
                if scene in TOWNS:
                    self.assertEqual(got["stores"], row["stores"][: len(got["stores"])])
                self.assertEqual(got["digests"], row["digests"][: PART // self.fixture["digest_every"]])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_player_maps as v

        row = self.rows[2, "attack"]
        for mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                got = v.trace(Path(os.environ["NORTHWIND_GAME"]), 2, "attack", 1200, mutation)
                self.assertNotEqual(got["digests"], row["digests"][: len(got["digests"])])


if __name__ == "__main__":
    unittest.main()
