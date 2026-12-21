"""G68 tests: B07 story object Unicorn packs (300 cases), freshness, and WRK sabotage detection."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import b07_story_packs as packs  # noqa: E402


class B07StoryPacksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture = json.loads(packs.OUT_FIXTURE.read_text(encoding="utf-8"))
        cls.doc = packs.OUT_DOC.read_text(encoding="utf-8")

    def test_six_packs_ordered_by_map_count_with_50_cases_each(self) -> None:
        plist = self.fixture["packs"]
        self.assertEqual(len(plist), 6)
        self.assertEqual(self.fixture["total_cases"], 300)
        map_counts = [len(p["maps"]) for p in plist]
        self.assertEqual(map_counts, sorted(map_counts, reverse=True))
        for p in plist:
            self.assertEqual(p["case_count"], 50)
            self.assertEqual(len(p["cases"]), 50)

    def test_check_cli_matches_live_unicorn(self) -> None:
        self.assertEqual(packs.main(["--check"]), 0)

    def test_key_effects_verified(self) -> None:
        by_id = {p["id"]: p for p in self.fixture["packs"]}
        # Chained warrior init sets frame 0x907
        cw_init = bytes.fromhex(by_id["chained-warrior"]["cases"][0]["rec_hex"])
        self.assertEqual(int.from_bytes(cw_init[1:3], "little"), 0x907)
        # Exit init writes mask 7 at +0x22, and found tick calls FS:1A3 with AL=3
        ex_init = bytes.fromhex(by_id["exit"]["cases"][0]["rec_hex"])
        self.assertEqual(int.from_bytes(ex_init[0x22:0x26], "little"), 7)
        self.assertTrue(any(c["slot"] == 0x1A3 and (c["eax"] & 0xFF) == 3 for row in by_id["exit"]["cases"] for c in row["calls"]))
        # Prison init sets frame 0x912
        pr_init = bytes.fromhex(by_id["prison"]["cases"][0]["rec_hex"])
        self.assertEqual(int.from_bytes(pr_init[1:3], "little"), 0x912)
        # Orb & Disease pickup (AH=8) zero +0x31 and +0x19
        for oid in ("orb-of-sight", "disease"):
            pickup = bytes.fromhex(by_id[oid]["cases"][1]["rec_hex"])
            self.assertEqual(pickup[0x31], 0)
            self.assertEqual(pickup[0x19], 0)
        # Phantom init sets +0x31=0x7F and +0x14=0xD8
        ph_init = bytes.fromhex(by_id["phantom"]["cases"][0]["rec_hex"])
        self.assertEqual(ph_init[0x31], 0x7F)
        self.assertEqual(ph_init[0x14], 0xD8)

    def test_sabotage_mutating_wrk_changes_digest(self) -> None:
        wrk = bytearray((packs.DEFAULT_GAME / "ARMY__01.WRK").read_bytes())
        # Flip initial frame byte at 0xf71 in chained warrior (0x907 -> 0x908)
        wrk[0xF71] ^= 1
        tampered = packs.build_payload(packs.DEFAULT_GAME, {"ARMY__01.WRK": bytes(wrk)})
        orig_cw = next(p for p in self.fixture["packs"] if p["id"] == "chained-warrior")
        tamp_cw = next(p for p in tampered["packs"] if p["id"] == "chained-warrior")
        self.assertNotEqual(orig_cw["cases_sha256"], tamp_cw["cases_sha256"])


if __name__ == "__main__":
    unittest.main()
