import json
from itertools import permutations
from pathlib import Path
import unittest


class ResearchCoverageTests(unittest.TestCase):
    def test_all_research_paths(self):
        data = json.loads((Path(__file__).parent / "fixtures/player-research.json").read_text())
        self.assertEqual(data["events"], [[2, 0], [3, 200]])
        self.assertEqual(len(data["cases"]), 33)
        for owner in range(3):
            for mask in range(4):
                available = [[16, 500]]
                if mask & 1:
                    available.append([22, 1000])
                if mask & 2:
                    available.append([26, 500])
                rows = [r for r in data["cases"] if r["owner"] == owner and r["mask"] == mask]
                self.assertCountEqual(
                    (tuple(r["order"]) for r in rows), permutations(i for i, _ in available)
                )
                for row in rows:
                    remaining = available.copy()
                    self.assertEqual(len(row["states"]), len(available) + 1)
                    self.assertEqual(row["states"][0], remaining)
                    for item, state in zip(row["order"], row["states"][1:]):
                        remaining = [pair for pair in remaining if pair[0] != item]
                        self.assertEqual(state, remaining)

    def test_target_modes(self):
        data = json.loads((Path(__file__).parent / "fixtures/player-research.json").read_text())
        self.assertEqual(
            [(i["code"], i["mode"]) for i in data["items"]],
            [(16, 1), (19, 2), (31, 2), (32, 2), (33, 2), (35, 1)],
        )
