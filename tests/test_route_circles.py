import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class RouteCirclesTests(unittest.TestCase):
    def test_the_walks_of_the_tour_on_the_x86(self) -> None:
        game = os.environ.get("NORTHWIND_GAME")
        if not game or not (Path(game) / "NORWIND.EXE").exists():
            self.skipTest("no game (branch game-files)")
        import make_route_circles_oracle as circles
        cpu = circles.oracle(Path(game))
        entry = next(m for m in json.loads(circles.FIXTURE.read_text(encoding="utf-8"))["maps"] if m["map"] == 8)
        blocked = circles.cells(entry["blocked"])
        for case in entry["cases"][:len(circles.NAMED[8])]:
            self.assertEqual(case, circles.walk(cpu, blocked, case["start"], tuple(case["goal"])))
        self.assertEqual("circle", entry["cases"][0]["how"])


if __name__ == "__main__":
    unittest.main()
