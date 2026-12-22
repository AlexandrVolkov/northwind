import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


class TemplatePointerTests(unittest.TestCase):
    def test_layout_and_low_word(self):
        f = json.loads((ROOT / "tests/fixtures/template-pointer.json").read_text())
        self.assertEqual(len(f["rows"]), 96)
        self.assertEqual(len(f["maps"]), 24)
        self.assertEqual(sum(sum(a["templates"] for a in r["armies"]) for r in f["rows"]), 11712)
        self.assertEqual({m["map"] for m in f["maps"]}, set(range(1, 11)) | {21, 22})
        for row in f["rows"]:
            for army, words in zip(row["armies"], row["words"]):
                for template, (lo, hi) in enumerate(words):
                    self.assertEqual(lo | hi << 8, (army["pointer"] + 171 * template) & 65535)
        for m in f["maps"]:
            canonical = next(
                r
                for r in f["rows"]
                if r["episode"] == m["episode"] and r["sound"] == m["sound"] and r["page"] == 0
            )
            self.assertEqual(m["armies"], canonical["armies"])
        for ep in ["game.epi", "demo.epi", "demo2.epi"]:
            for sound in [0, 1]:
                rows = [r for r in f["rows"] if r["episode"] == ep and r["sound"] == sound]
                self.assertEqual(len({r["words"][2][12][1] for r in rows}), 16)
                self.assertEqual(len({r["words"][2][12][0] for r in rows}), 1)
        old = json.loads((ROOT / "tests/fixtures/template-6a-snapshot-plan.json").read_text())
        for sound in [0, 1]:
            row = next(
                r for r in f["rows"] if r["episode"] == "game.epi" and r["sound"] == sound and r["page"] == 0
            )
            self.assertEqual(
                [a["relative"] for a in row["armies"]],
                [a["dat_rel_from_6a2"] for a in old[f"unicorn_sound{sound}"]["slots"]],
            )

    @unittest.skipUnless(os.environ.get("NORTHWIND_GAME"), "needs original game files")
    def test_native_and_mutations(self):
        import verify_template_pointer as a

        game = Path(os.environ["NORTHWIND_GAME"])
        f = json.loads((ROOT / "tests/fixtures/template-pointer.json").read_text())
        self.assertEqual(a.generate(game), f)
        reference = [r for r in f["rows"] if r["page"] == 0]
        for m in a.MUTATIONS:
            with self.subTest(mutation=m):
                changed = a.generate(game, m, all_bases=False)
                self.assertTrue(all(x["sha256"] != y["sha256"] for x, y in zip(reference, changed["rows"])))
