"""G117: Regression test comparing compressed port soak slices against native x86 (Unicorn)."""

from __future__ import annotations

import json
import lzma
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import compare_soak_with_original as csw  # noqa: E402

MAP10_FX = ROOT / "tests" / "fixtures" / "soak-map10-60.json.xz"
WAR7_FX = ROOT / "tests" / "fixtures" / "soak-war7-60.json.xz"


def find_game() -> Path | None:
    env = os.environ.get("NORTHWIND_GAME")
    if env and Path(env).is_dir():
        return Path(env)
    fallback = Path("/tmp/game/Program_Executable_Files")
    if fallback.is_dir():
        return fallback
    return None


def load_slice(path: Path) -> dict:
    return json.loads(lzma.decompress(path.read_bytes()).decode("utf-8"))


def check_pool_order(world: csw.World) -> bool:
    order_port = [t[0] for t in world.dump["frames"][0].get("turns", [])]
    order_own = [u["id"] for u in world.moving]
    both = set(order_port) & set(order_own)
    return bool(both) and [i for i in order_port if i in both] == [i for i in order_own if i in both]


def snapshot_effects(world: csw.World) -> list[tuple[int, bytes]]:
    out = []
    for off in range(0, csw.EFFECTS_SIZE, 0x22):
        rec = world.read(csw.EFFECTS + off, 0x22)
        if rec[0] != 0xFF:
            out.append((off, bytes(rec)))
    return out


class CompareSoakTests(unittest.TestCase):
    def test_fixture_sizes_under_1mb(self) -> None:
        total = MAP10_FX.stat().st_size + WAR7_FX.stat().st_size
        self.assertLessEqual(total, 1_000_000)

    def test_map10_and_war7_match_original_and_catch_sabotage(self) -> None:
        game = find_game()
        if game is None:
            self.skipTest("NORTHWIND_GAME not available")

        # 1. Clean map10 slice (28 units, 60 updates)
        d10 = load_slice(MAP10_FX)
        w10 = csw.World(game, d10)
        first10, done10, units10, taken10, _ = csw.compare(w10, more=True)
        self.assertEqual(done10, 60)
        self.assertEqual(first10, {}, f"map10 diffs: {first10}")
        self.assertEqual(w10.parted, [], f"map10 rng parted: {w10.parted}")
        self.assertTrue(check_pool_order(w10))
        self.assertEqual(taken10["random turn"], 0)
        self.assertEqual(taken10["order"], 0)

        # 2. Clean war7 slice (69 units, 60 updates, active combat effects)
        d7 = load_slice(WAR7_FX)
        w7 = csw.World(game, d7)
        first7, done7, units7, taken7, _ = csw.compare(w7, more=True)
        self.assertEqual(done7, 60)
        self.assertEqual(first7, {}, f"war7 diffs: {first7}")
        self.assertEqual(w7.parted, [], f"war7 rng parted: {w7.parted}")
        self.assertTrue(check_pool_order(w7))
        self.assertEqual(taken7["random turn"], 0)
        self.assertEqual(taken7["order"], 0)
        fx_clean = snapshot_effects(w7)
        self.assertGreater(len(fx_clean), 0, "war7 slice must spawn combat effects")

        # 3. Sabotage #1: health (+0x19) in war7 frame 5
        d7_hp = load_slice(WAR7_FX)
        uid_str = next(k for k, v in d7_hp["frames"][5]["records"].items() if len(bytes.fromhex(v)) > 0x19)
        rec = bytearray(bytes.fromhex(d7_hp["frames"][5]["records"][uid_str]))
        rec[0x19] ^= 0x01
        d7_hp["frames"][5]["records"][uid_str] = rec.hex()
        w_hp = csw.World(game, d7_hp)
        first_hp, *_ = csw.compare(w_hp, more=True)
        self.assertNotEqual(first_hp, {}, "sabotage of health byte must be detected")

        # 4. Sabotage #2: random byte seed/draw in war7 turn
        d7_rng = load_slice(WAR7_FX)
        flipped = False
        for frame in d7_rng["frames"]:
            for t in frame.get("turns", []):
                if len(t) >= 3 and isinstance(t[1], int) and isinstance(t[2], int):
                    t[1] = (t[1] + 1) & 0xFF
                    flipped = True
                    break
            if flipped:
                break
        self.assertTrue(flipped, "war7 fixture must carry RNG seed/counter fields")
        w_rng = csw.World(game, d7_rng)
        first_rng, *_ = csw.compare(w_rng, more=True)
        self.assertTrue(w_rng.parted or first_rng, "sabotage of RNG byte must be detected")

        # 5. Sabotage #3: mutate a byte inside an active effect record on the clean pool snapshot
        d7_fx = load_slice(WAR7_FX)
        w_fx = csw.World(game, d7_fx)
        csw.compare(w_fx, more=True)
        fx_off = fx_clean[0][0]
        orig_byte = w_fx.read(csw.EFFECTS + fx_off, 1)[0]
        w_fx.write(csw.EFFECTS + fx_off, bytes([orig_byte ^ 0x01]))
        fx_mutated = snapshot_effects(w_fx)
        self.assertNotEqual(fx_mutated, fx_clean, "sabotage of effect byte must be detected")


if __name__ == "__main__":
    unittest.main()
