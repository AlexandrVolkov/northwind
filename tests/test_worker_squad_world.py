import base64
import json
import os
from pathlib import Path
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class WorkerSquadWorldTests(unittest.TestCase):
    def test_coverage(self):
        fixture = json.loads((ROOT / "tests/fixtures/worker-squad-world.json").read_text())
        import verify_worker_squad_world as oracle

        self.assertEqual({(r["army"], r["job"], r["stress"]) for r in fixture["rows"]}, set(oracle.PROFILES))
        for row in fixture["rows"]:
            self.assertEqual(len(row["tapes"]), 300)
            self.assertEqual([f["time"] for f in row["frames"]], list(range(1, 301)))
            self.assertEqual(len(bytes.fromhex(row["loaded"]["squad"])), 0x52)
            self.assertEqual(len(row["loaded"]["workers"]), 4)
            for tape in row["tapes"]:
                self.assertGreater(len(zlib.decompress(base64.b64decode(tape["input"]))), 0x1A35)
                self.assertEqual(len(tape["sha256"]), 64)
            frames = row["frames"]
            self.assertEqual(
                int.from_bytes(bytes.fromhex(frames[-1]["squad"])[34:38], "little"), 2 if row["stress"] else 4
            )
            # A real loaded worker returns cargo in every profile; no teleport or handoff stub.
            self.assertTrue(any(bytes.fromhex(f["workers"][1])[49] == 0 for f in frames))
            if row["stress"]:
                self.assertTrue(all(bytes.fromhex(w)[25] >= 128 for w in frames[-1]["workers"][2:]))
                if row["job"] == "ore":
                    self.assertEqual(
                        int.from_bytes(bytes.fromhex(frames[-1]["receivers"][2])[36:40], "little"), 0
                    )
            elif row["job"] == "ore":
                self.assertEqual(
                    int.from_bytes(bytes.fromhex(frames[-1]["receivers"][2])[36:40], "little"), 7892
                )
                self.assertTrue(any(bytes.fromhex(f["workers"][0])[49] == 1 for f in frames))
            self.assertEqual(row["hits"]["42BB"], 300)

    def test_production_capture(self):
        from worker_squad_world_report import normalized, render

        native = json.loads((ROOT / "tests/fixtures/worker-squad-world.json").read_text())
        production = json.loads((ROOT / "tests/fixtures/worker-squad-world-scene.json").read_text())
        self.assertEqual(len(production["rows"]), 8)
        for n, p in zip(native["rows"], production["rows"]):
            self.assertEqual((n["army"], n["job"], n["stress"]), (p["army"], p["job"], p["stress"]))
            self.assertEqual(n["loaded"]["rng"], p["loaded"]["rng"])
            self.assertEqual(n["loaded"]["resources"], p["loaded"]["resources"])
            self.assertEqual([f["time"] for f in p["frames"]], list(range(1, 301)))
            self.assertEqual(
                [normalized(r, n["references"]) for r in n["loaded"]["workers"]],
                [normalized(r, p["references"]) for r in p["loaded"]["workers"]],
            )
        worker_body = json.loads((ROOT / "tests/fixtures/worker-squad-wrk.json").read_text())
        self.assertEqual(len(worker_body["rows"]), 4)
        for r in worker_body["rows"]:
            self.assertEqual(r["updates"], 149)
            self.assertGreater(r["pre_commands"], 0)
            self.assertEqual(len(r["workers"]), 4)
            self.assertTrue(all(w["rng_differences"] == [] for w in r["workers"]))
        self.assertEqual(
            render(native, production, worker_body), (ROOT / "docs/worker-squad-world.md").read_text()
        )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_worker_squad_world as oracle

        self.assertEqual(
            oracle.generate(Path(os.environ["NORTHWIND_GAME"])),
            json.loads((ROOT / "tests/fixtures/worker-squad-world.json").read_text()),
        )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_worker_squad_world as oracle

        fixture = json.loads((ROOT / "tests/fixtures/worker-squad-world.json").read_text())
        for mutation in oracle.MUTATIONS:
            job = mutation[3]
            expected = next(
                r for r in fixture["rows"] if r["army"] == 2 and r["job"] == job and not r["stress"]
            )
            with self.subTest(mutation=mutation):
                changed = oracle.generate(
                    Path(os.environ["NORTHWIND_GAME"]), profiles=[(2, job, False)], mutation=mutation
                )["rows"][0]
                self.assertEqual(len(changed["frames"]), 300)  # clean native return, not an emulator crash
                self.assertNotEqual(changed["frames"], expected["frames"])
                self.assertNotEqual(
                    [t["sha256"] for t in changed["tapes"]], [t["sha256"] for t in expected["tapes"]]
                )
