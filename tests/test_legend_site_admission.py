"""Keep C167's executed x86 terrain evidence bound to its actual map and sites."""

import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LegendAdmissionFixtureTests(unittest.TestCase):
    def test_native_evidence_matches_current_inputs_and_every_selected_cell(self):
        fixture = json.loads((ROOT / "tests/fixtures/legend-sites-admission.json").read_text())
        config = json.loads((ROOT / "data/remake_legends.json").read_text())
        inputs = [
            ROOT / "assets/imported/map.json",
            ROOT / "assets/imported/templates.json",
            ROOT / "data/remake_legends.json",
        ]
        for path in inputs:
            self.assertEqual(
                hashlib.sha256(path.read_bytes()).hexdigest(), fixture["inputs_sha256"][path.name]
            )
        self.assertEqual({row["id"] for row in fixture["legends"]}, {row["id"] for row in config["legends"]})
        for spec in config["legends"]:
            row = next(row for row in fixture["legends"] if row["id"] == spec["id"])
            self.assertEqual(row["square"], spec["square"])
            self.assertEqual(row["case_count"], spec["square"][2] ** 2 * 8)
            self.assertEqual(row["blocked"], [])
            self.assertTrue(row["zero_movement_sabotage_rejected"])


if __name__ == "__main__":
    unittest.main()
