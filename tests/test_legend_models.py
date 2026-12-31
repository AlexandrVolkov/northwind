"""31.12: the plan of the legends' frames and the sheets of their models (tools/legend_model_plan.py, tools/legend_model_sheets.py)."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from legend_model_plan import plan


class LegendModels(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads((ROOT / "data/remake_legend_models.json").read_text(encoding="utf-8"))
        self.all = self.plan["legends"] + self.plan["falls"]

    def sheet(self, key):
        return json.loads((ROOT / f"assets/remake/legends/LEGENDS_DAT_{key}.json").read_text(encoding="utf-8"))

    def test_the_plan_is_reproducible(self):
        self.assertEqual(self.plan, plan())

    def test_walk_strike_and_fall_are_whole(self):
        for legend in self.plan["legends"]:
            kinds = {}
            for _, anim, direction, phase, count in legend["frames"]:
                kinds.setdefault((anim, direction, count), []).append(phase)
            self.assertTrue(all(sorted(set(p)) == list(range(k[2])) for k, p in kinds.items()), legend["name"])
            for anim in ("walk", "attack"):
                self.assertEqual(len({d for a, d, _ in kinds if a == anim}), 8, legend["name"])
            falls = {d for a, d, _ in kinds if a == "death"} | {f["direction"] for f in self.plan["falls"] if f["name"] == legend["name"]}
            self.assertEqual(falls, set("NESW"), legend["name"])
        for fall in self.plan["falls"]:   # the 256 numbers A4DF runs through
            self.assertEqual([f[0] for f in fall["frames"] + fall["remains"]], list(range(374, 630)))

    def test_every_frame_has_its_picture_inside_the_sheet(self):
        from struct import unpack
        for legend in self.all:
            cells = self.sheet(legend["key"]); numbers = [f[0] for f in legend["frames"] + legend.get("remains", [])]
            self.assertEqual(sorted(map(int, cells["frames"])), sorted(numbers), legend["name"])
            head = (ROOT / f"assets/remake/legends/LEGENDS_DAT_{legend['key']}.webp").read_bytes()[:30]
            self.assertEqual(head[12:16], b"VP8X"); wide, high = (unpack("<I", head[i:i + 3] + b"\0")[0] + 1 for i in (24, 27))
            for x, y, w, h, _, _ in cells["frames"].values():
                self.assertTrue(x >= 1 and y >= 1 and (x + w + 1) * cells["scale"] <= wide and (y + h + 1) * cells["scale"] <= high)

    def test_not_smaller_than_the_ballista(self):
        ballista = json.loads((ROOT / "assets/remake/hd/ARMY__02_DAT_26.json").read_text(encoding="utf-8"))["frames"]
        for legend in self.plan["legends"]:
            cells = self.sheet(legend["key"])["frames"]
            for heading, n in (("S", 2908), ("SE", 2898), ("E", 2888)):
                frame = next(f[0] for f in legend["frames"] if f[1:3] == ["walk", heading])
                _, _, w, h, _, _ = cells[str(frame)]; _, _, bw, bh, _, _ = ballista[str(n)]
                self.assertGreater(h, bh, (legend["name"], heading)); self.assertGreater(w * h, bw * bh, (legend["name"], heading))


if __name__ == "__main__":
    unittest.main()
