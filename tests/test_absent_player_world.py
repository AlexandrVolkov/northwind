import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class AbsentPlayerWorldTests(unittest.TestCase):
    def test_coverage(self):
        import verify_absent_player_world as oracle

        fixture = json.loads((ROOT / "tests/fixtures/absent-player-world.json").read_text())
        self.assertEqual([r["case"] for r in fixture["rows"]], oracle.cases())
        self.assertEqual(sum(r["steps"] for r in fixture["rows"]), 28672)
        for r in fixture["rows"]:
            self.assertEqual(r["after"]["time"], r["start"]["time"] + 2048)
            start_ai, after_ai = bytes.fromhex(r["start"]["ai"]), bytes.fromhex(r["after"]["ai"])
            self.assertEqual(
                int.from_bytes(after_ai[1:5], "little") - int.from_bytes(start_ai[1:5], "little"), 2048
            )
            self.assertEqual([p["time"] for p in r["checkpoints"]], list(range(128, 2049, 128)))
            self.assertEqual(bytes.fromhex(r["restored"]["participant"])[0x16], 0)
            self.assertTrue(all(o["occupancy_references_after"] == 0 for o in r["removed"]))
            self.assertFalse(any(o["army"] == 2 and o["template"] == 20 for o in r["start"]["objects"]))
            self.assertEqual(r["before"]["resources"], r["start"]["resources"])
            for k in range(4):
                self.assertEqual(
                    r["start"]["resources"][k] + r["resource_increases"][k] - r["resource_decreases"][k],
                    r["after"]["resources"][k],
                )
            if not r["case"]["temporary_ai"]:
                self.assertEqual(r["allocations"], [])
                self.assertEqual(r["orders"], [])
                self.assertEqual(r["resource_decreases"], [0] * 4)
            self.assertEqual(r["repair_candidates"], [])
            self.assertFalse(any(not a["structure"] for a in r["allocations"]))

        def result(m):
            return next(
                r
                for r in fixture["rows"]
                if r["case"] == dict(map=m, player={1: 0, 9: 2}[m], remove_castle=False, temporary_ai=True)
            )

        self.assertEqual([(a["step"], a["template"]) for a in result(1)["allocations"]], [(663, 9)])
        self.assertEqual(
            [(a["step"], a["template"]) for a in result(9)["allocations"]], [(693, 9), (1173, 4)]
        )
        self.assertEqual(result(1)["resource_decreases"], [0, 30, 50, 0])
        self.assertEqual(result(9)["resource_decreases"], [30, 80, 130, 2])

    def test_report(self):
        from absent_player_world_report import render

        fixture = json.loads((ROOT / "tests/fixtures/absent-player-world.json").read_text())
        self.assertEqual(render(fixture), (ROOT / "docs/c125-absent-world.md").read_text())

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_absent_player_world as oracle

        self.assertEqual(
            oracle.generate(Path(os.environ["NORTHWIND_GAME"])),
            json.loads((ROOT / "tests/fixtures/absent-player-world.json").read_text()),
        )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_absent_player_world as oracle

        fixture = json.loads((ROOT / "tests/fixtures/absent-player-world.json").read_text())
        case = dict(map=1, player=0, remove_castle=False, temporary_ai=True)
        expected = next(r for r in fixture["rows"] if r["case"] == case)
        for mutation in oracle.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = oracle.generate(Path(os.environ["NORTHWIND_GAME"]), [case], mutation=mutation)[
                    "rows"
                ][0]
                self.assertEqual(changed["after"]["time"], 2048)
                self.assertNotEqual(changed["after"], expected["after"])
                self.assertNotEqual(
                    (changed["allocations"], changed["resource_decreases"], changed["resource_increases"]),
                    (expected["allocations"], expected["resource_decreases"], expected["resource_increases"]),
                )
