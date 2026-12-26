"""Tests and real x86/input sabotage checks for G120/G136 (revisit WRK AH counts)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import revisit_scripts_audit as rsa  # noqa: E402


class RevisitScriptsTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fx = json.loads(rsa.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fx["templates"]), 20)
        self.assertEqual([m["map"] for m in fx["g136_execution_counts"]], [1, 2, 7, 9])
        for m in fx["g136_execution_counts"]:
            # 3396, 2D9E, and FC63 must have 0 WRK calls on every map
            for p in ("3396", "2D9E", "FC63"):
                rows = [e for e in m["entries"] if e["path"] == p]
                self.assertEqual(sum(r["total_calls"] for r in rows), 0, f"Map {m['map']} {p} must have 0 WRK calls")
            # 10E19 must have AH=1 (4346) and AH=0 only via A866/97A6 (newly spawned during catch-up)
            e10 = [e for e in m["entries"] if e["path"] == "10E19"]
            self.assertTrue(any(e["ah"] == 1 and e["site"] == "LE1:4346" and e["total_calls"] > 10000 for e in e10))
            ah0_sites = {e["site"] for e in e10 if e["ah"] == 0}
            self.assertTrue(ah0_sites.issubset({"LE1:A866", "LE1:97A6"}))
        # No hardcoded /tmp paths
        self.assertNotIn("/tmp/", (ROOT / "tools" / "revisit_scripts_audit.py").read_text(encoding="utf-8"))
        self.assertEqual(rsa.render_doc(fx), rsa.DOC_PATH.read_text(encoding="utf-8"))

    def test_live_x86_and_input_sabotage(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").is_file():
            self.skipTest("NORTHWIND_GAME not available")
        game = Path(game_env)

        # Sabotage #1 (input mutation): away_steps=0 on map 1 -> 10E19 must run 0 WRK ticks
        zero_away = rsa.measure_campaign_paths(game, maps=(1,), away_steps=0)[0]
        e10_zero = [e for e in zero_away["entries"] if e["path"] == "10E19"]
        self.assertEqual(sum(e["total_calls"] for e in e10_zero), 0, "With away_steps=0, 10E19 must make 0 WRK calls")

        # Sabotage #2 (real x86 instruction byte): patch LE1:4343 mov ah, 1 -> mov ah, 0
        # On map 1 catch-up, LE1:4346 must immediately switch from AH=1 to AH=0!
        sab_x86 = rsa.measure_campaign_paths(game, maps=(1,), away_steps=100, patch_4344_ah=0)[0]
        e10_sab = [e for e in sab_x86["entries"] if e["path"] == "10E19"]
        self.assertTrue(
            any(e["site"] == "LE1:4346" and e["ah"] == 0 and e["total_calls"] > 1000 for e in e10_sab),
            "Patching LE1:4344 (mov ah, 1 -> 0) must be detected as AH=0 calls at LE1:4346!",
        )


if __name__ == "__main__":
    unittest.main()
