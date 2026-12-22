"""G48 tests: evidence table for all 29 missing pool effect types from G43."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import missing_pool_effects_evidence as g48  # noqa: E402


class MissingPoolEffectsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.g43 = json.loads(g48.G43_FIXTURE.read_text(encoding="utf-8"))
        cls.fixture = json.loads(g48.FIXTURE_PATH.read_text(encoding="utf-8"))
        cls.doc = g48.DOC_PATH.read_text(encoding="utf-8")

    def test_covers_every_g43_missing_requested_effect_and_report_in_sync(self) -> None:
        g43_missing = {
            (r["army"], r["type"])
            for r in self.g43["effects"]
            if r["status"] == "не в пуле (запрашивается)"
        }
        g48_keys = {(e["army"], e["type"]) for e in self.fixture["entries"]}
        self.assertLessEqual(g43_missing, g48_keys)   # G43 no longer reports the types wired since
        self.assertEqual(self.fixture["count"], len(g48_keys))
        self.assertEqual(len(self.fixture["entries"]), 29)
        self.assertIn("## Что сделать Claude", self.doc)

        for e in self.fixture["entries"]:
            self.assertEqual(len(bytes.fromhex(e["dat_raw_hex"])), 7)
            self.assertEqual(e["annotation_status"], "ported")
            marker = f"| `ARMY__{e['army']:02d}` | `{e['type_hex']}` | `{e['dat_offset_hex']}` |"
            self.assertIn(marker, self.doc)

    def test_sabotage_corrupted_dat_hex_or_dropped_entry_detected(self) -> None:
        # Sabotage 1: drop one entry -> render_markdown changes
        bad = dict(self.fixture, count=self.fixture["count"] - 1, entries=self.fixture["entries"][:-1])
        self.assertNotEqual(g48.render_markdown(bad), self.doc)

        # Sabotage 2: flip a byte in raw 7-byte DAT record -> render_markdown changes
        tampered = json.loads(json.dumps(self.fixture))
        orig_hex = tampered["entries"][0]["dat_raw_hex"]
        tampered["entries"][0]["dat_raw_hex"] = "ff" + orig_hex[2:]
        self.assertNotEqual(g48.render_markdown(tampered), self.doc)

    def test_live_regeneration_matches_fixture(self) -> None:
        if not (g48.DEFAULT_GAME / "ARMY__00.DAT").exists():
            self.skipTest("NORTHWIND_GAME not present")
        live = g48.build_payload(g48.DEFAULT_GAME)
        self.assertEqual(live, self.fixture)


if __name__ == "__main__":
    unittest.main()
