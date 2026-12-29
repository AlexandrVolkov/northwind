"""The captured blocked start is terrain refusal, with actual 7D4C evidence."""

import copy
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RouteAdmissionEvidenceTests(unittest.TestCase):
    @staticmethod
    def fixture():
        return json.loads((ROOT / "tests/fixtures/route-admission.json").read_text())

    def test_start_is_refused_by_terrain_and_not_another_occupant(self):
        fixture = self.fixture()
        capture = fixture["captured"]
        previous = json.loads((ROOT / "tests/fixtures/route-failure.json").read_text())["captured"]
        self.assertEqual(capture["admission_sha256"], previous["admission_sha256"])
        self.assertEqual(capture["actor"]["record"], previous["actor"]["record"])
        self.assertEqual(
            hashlib.sha256(base64.b64decode(capture["admission"])).hexdigest(), capture["admission_sha256"]
        )
        details = capture["admission_details"]
        cells = {tuple(c["cell"]): c for c in details["cells"]}
        start = cells[tuple(capture["start"])]
        self.assertEqual(start["occupied"], [0, capture["actor"]["Id"], 0])
        self.assertFalse(start["fire_stops"])
        self.assertFalse(start["hard_object"])
        self.assertEqual(start["probe_code"], 255)
        terrain = bytes.fromhex(start["property"])[0]
        self.assertEqual(terrain, 0)
        self.assertEqual(bytes.fromhex(details["parameters"])[0x58 + (terrain & 15)], 0)
        contour = cells[tuple(capture["contour_position"])]
        self.assertEqual(contour["probe_code"], 0)
        self.assertEqual(len(fixture["x86"]["cells"]), len(details["cells"]))
        expected = {(tuple(c["cell"]), c["probe_code"], c["hard_object"]) for c in details["cells"]}
        actual = {(tuple(c["cell"]), c["code"], c["hard_object"]) for c in fixture["x86"]["cells"]}
        self.assertEqual(actual, expected)

    def test_the_bear_was_born_in_forest_and_lost_it_while_walking(self):
        fixture = self.fixture()
        capture = fixture["captured"]
        watched = capture["watched_actor"]
        self.assertEqual(capture["actor"]["born_position"], [3920, 2096])
        self.assertEqual(watched[0]["cell"], [122, 65])
        self.assertTrue(watched[0]["forest"])
        self.assertEqual(watched[0]["admission"], 0)
        last_forest = next(e for e in watched if e["tick"] == 14364)
        first_ground = next(e for e in watched if e["tick"] == 14365)
        self.assertEqual(last_forest["cell"], first_ground["cell"])
        self.assertEqual(last_forest["cell"], capture["start"])
        self.assertEqual(last_forest["map"], fixture["initial_start"]["map"])
        self.assertEqual((last_forest["forest"], last_forest["admission"]), (True, 0))
        self.assertEqual((first_ground["forest"], first_ground["admission"]), (False, 255))
        self.assertNotEqual(first_ground["position"], capture["admission_details"]["position"])

    @unittest.skipUnless(
        os.environ.get("NORTHWIND_GAME") and importlib.util.find_spec("unicorn"),
        "original game and Unicorn required",
    )
    def test_original_admission_and_terrain_sabotage(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from route_admission_oracle import run

        fixture = self.fixture()
        capture = fixture["captured"]
        self.assertEqual(run(Path(os.environ["NORTHWIND_GAME"]), capture), fixture["x86"])
        mutant = copy.deepcopy(capture)
        start = next(c for c in mutant["admission_details"]["cells"] if c["cell"] == mutant["start"])
        prop = bytearray.fromhex(start["property"])
        prop[0] = 0x11  # Forest is accepted by the captured bear; the expected refusal must fail.
        start["property"] = prop.hex()
        with self.assertRaisesRegex(ValueError, "ProbeArea differs from x86"):
            run(Path(os.environ["NORTHWIND_GAME"]), mutant)


if __name__ == "__main__":
    unittest.main()
