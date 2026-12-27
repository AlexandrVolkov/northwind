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

    def test_lab_world_payments(self):
        data = json.loads((Path(__file__).parent / "fixtures/lab-world.json").read_text())
        (row,) = data["rows"]
        every = data["digest_every"]
        self.assertEqual(row["lab_action"], "pay")
        self.assertTrue(data["sound"])
        self.assertEqual(len(row["research"]), row["updates"] // every)
        self.assertEqual(len(row["research"]), len(row["stores"]))
        costs = []
        for tree, items, raw in row["research"]:
            self.assertEqual(len(bytes.fromhex(tree)) % 3, 0)
            self.assertEqual(len(bytes.fromhex(items)), 20)
            lab = bytes.fromhex(raw)
            if lab and lab[0]:
                self.assertEqual((lab[1], lab[2], lab[7]), (1, 1, 16))
                left = int.from_bytes(lab[3:7], "little")
                if not costs or left != costs[-1]:
                    costs.append(left)
        self.assertEqual(costs, list(range(500, 429, -10)))

    def test_demolition_during_research(self):
        base = Path(__file__).parent / "fixtures"
        pay = json.loads((base / "lab-world.json").read_text())["rows"][0]
        pull = json.loads((base / "lab-world-pull.json").read_text())["rows"][0]
        self.assertEqual(pull["orders"][-1][:2], [3301, "pull"])
        self.assertEqual(pull["rng"][:3300*6], pay["rng"][:3300*6])
        for key in ("research", "digests", "stores"):
            self.assertEqual(pull[key][:55], pay[key][:55])
        self.assertEqual(bytes.fromhex(pull["research"][54][2])[0], 1)
        self.assertTrue(all(not r[2] for r in pull["research"][55:]))
