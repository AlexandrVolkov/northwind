import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from legend_sites import MAP, SCENARIO, read_inputs, scan
import json

TEMPLATES = MAP.with_name("templates.json")


class LegendSiteTests(unittest.TestCase):
    def test_map1_landmarks_are_real_scenario_castles(self):
        m, s = read_inputs(MAP, SCENARIO)
        report = scan(m, s, json.loads(TEMPLATES.read_text()))
        self.assertEqual(
            [(x["leader"], x["cell"]) for x in report["landmarks"]], [("Олег", [19, 22]), ("Илья", [61, 63])]
        )
        self.assertFalse(report["road_verified"])

    def test_every_emitted_square_is_dry_and_has_no_scenario_object(self):
        m, s = read_inputs(MAP, SCENARIO)
        objects = [(o["raw_x"] // 32, o["raw_y"] // 32) for slot in s["slots"] for o in slot["objects"]]
        templates = json.loads(TEMPLATES.read_text())
        report = scan(m, s, templates)
        for region in report["regions"]:
            x0, x1, y0, y1 = region["bounds"]
            for c in region["candidates"]:
                x, y = c["top_left"]
                self.assertTrue(x0 <= x and x + c["size"] <= x1 and y0 <= y and y + c["size"] <= y1)
                for oy in range(y, y + c["size"]):
                    for ox in range(x, x + c["size"]):
                        self.assertIn(
                            m["terrain"][m["cells"][oy * m["width"] + ox] & 0xFFFF], region["priority"]
                        )
                self.assertFalse(
                    any(x <= ox < x + c["size"] and y <= oy < y + c["size"] for ox, oy in objects)
                )
        # Independently reconstruct every placed object's template footprint and assert no candidate intersects it.
        occupied = set()
        for slot in s["slots"]:
            for obj in slot["objects"]:
                raw = bytes.fromhex(
                    templates["armies"][obj["template_file"]]["templates"][obj["template_index"]][
                        "raw_record_hex"
                    ]
                )
                cx, cy, fw, fh = obj["raw_x"] // 32, obj["raw_y"] // 32, raw[3], raw[4]
                occupied.update(
                    (cx - fw // 2 + dx, cy - fh // 2 + dy) for dy in range(fh) for dx in range(fw)
                )
        for region in report["regions"]:
            for c in region["candidates"]:
                x, y = c["top_left"]
                self.assertFalse(
                    any((x + dx, y + dy) in occupied for dy in range(c["size"]) for dx in range(c["size"]))
                )

    def test_region_scan_has_concrete_map1_candidates(self):
        m, s = read_inputs(MAP, SCENARIO)
        regions = {r["id"]: r["candidates"] for r in scan(m, s, json.loads(TEMPLATES.read_text()))["regions"]}
        self.assertTrue(regions["south_of_oleg"])
        self.assertTrue(regions["north_of_ilya"])
        self.assertTrue(regions["northeast_forest"])
        for candidates in regions.values():
            fractions = [c["forest_fraction"] for c in candidates]
            self.assertEqual(fractions, sorted(fractions, reverse=True))


if __name__ == "__main__":
    unittest.main()
