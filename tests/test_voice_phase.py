import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class VoicePhaseTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "tests/fixtures/voice-phase.json").read_text())

    def test_running_game_has_the_layout_of_the_loader(self):
        for row in self.fixture["rows"]:
            live = self.fixture["live"][row["sound"]]
            self.assertEqual(live["sound"], row["sound"])
            self.assertEqual((live["block"] & 0xFFF, live["pool"] & 0xFFF), (0, 0))
            self.assertEqual([d - live["block"] for d in live["dat"]], row["offsets"])
            self.assertEqual([(live["pool"] - d) & 255 for d in live["dat"]], row["phases"])

    def test_the_first_step_walks_the_objects(self):
        for row in self.fixture["rows"]:
            self.assertEqual(row["first_1c4f"], 1)
            self.assertTrue(row["walks_on_even_frames"])

    def test_without_sound_it_is_the_run_of_c124(self):
        phantom = json.loads((ROOT / "tests/fixtures/start-phantom.json").read_text())["rows"]
        for row in self.fixture["rows"]:
            if not row["sound"]:
                other = next(r for r in phantom if r["seed"] == row["seed"] and not r["moving"])
                self.assertEqual(row["rng"], [f["rng"] for f in other["frames"][: len(row["rng"])]])

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_native(self):
        import verify_voice_phase as v

        self.assertEqual(v.generate(Path(os.environ["NORTHWIND_GAME"])), self.fixture)

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original files")
    def test_valid_mutations(self):
        import verify_voice_phase as v

        game = Path(os.environ["NORTHWIND_GAME"])
        expected = next(r for r in self.fixture["rows"] if r["sound"] == 1 and r["seed"] == 0)
        for mutation in v.MUTATIONS:
            with self.subTest(mutation=mutation):
                changed = v.trace(game, 1, 0, mutation=mutation)
                self.assertEqual(changed["phases"], expected["phases"])
                self.assertNotEqual(changed["rng"], expected["rng"])


if __name__ == "__main__":
    unittest.main()
