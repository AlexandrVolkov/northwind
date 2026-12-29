"""The guarded live failure and the original machine-code cycle evidence."""

import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((ROOT / "tests/fixtures/route-failure.json").read_text())


class RouteFailureEvidenceTests(unittest.TestCase):
    def test_capture_and_minimal_control(self):
        capture = FIXTURE["captured"]
        grid = base64.b64decode(capture["admission"])
        self.assertEqual(hashlib.sha256(grid).hexdigest(), capture["admission_sha256"])
        self.assertEqual(capture["operations"], 1000001)
        x, y = capture["contour_position"]
        w = capture["width"]
        h = capture["height"]
        self.assertTrue(
            all(
                grid[(y + dy) * w + x + dx] == 0
                for dx, dy in ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
            )
        )
        closed, opened = FIXTURE["minimal"]
        left, right = (base64.b64decode(c["input"]["admission"]) for c in (closed, opened))
        changed = [i for i, (a, b) in enumerate(zip(left, right)) if a != b]
        sx, sy = closed["input"]["start"]
        self.assertEqual(changed, [sy * closed["input"]["width"] + sx])
        self.assertIsNotNone(closed["x86"]["cycle"])
        self.assertIsNone(opened["x86"]["cycle"])
        self.assertEqual(opened["x86"]["returned"], {"found": False, "length": 0})
        cycle = closed["x86"]["cycle"]
        self.assertEqual(cycle["repeated"]["probes"] - cycle["first"]["probes"], 8)

    @unittest.skipUnless(
        os.environ.get("NORTHWIND_GAME") and importlib.util.find_spec("unicorn"),
        "original game and Unicorn required",
    )
    def test_machine_code_cycle_and_clear_start_control(self):
        sys.path.insert(0, str(ROOT / "tools"))
        from route_failure_oracle import run

        for case in FIXTURE["minimal"]:
            actual = run(Path(os.environ["NORTHWIND_GAME"]), case["input"])
            self.assertEqual(actual, case["x86"])
        actual = run(Path(os.environ["NORTHWIND_GAME"]), FIXTURE["captured"])
        self.assertEqual(actual, FIXTURE["captured_x86"])
