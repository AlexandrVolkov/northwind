"""G57 tests: 29 missing pool effect Unicorn update oracles and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import verify_missing_pool_effects as g57  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class MissingPoolEffectsOraclesTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = g57.build_report(GAME_DIR)
        self.assertEqual(g57.DEFAULT_FIXTURE.read_text(encoding="utf-8"), json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        self.assertEqual(g57.DEFAULT_DOC.read_text(encoding="utf-8"), g57.render_markdown(report))
        self.assertEqual(report["total_effects"], 29)
        self.assertEqual(report["clean_ok_count"], 29)
        self.assertEqual(report["error_count"], 0)
        self.assertEqual(report["ticks_per_effect"], 60)
        self.assertIn("## Что сделать Claude", g57.DEFAULT_DOC.read_text(encoding="utf-8"))

    def test_sabotage_corrupted_wrk_changes_trace_hash(self) -> None:
        base = g57.build_report(GAME_DIR)
        base_a4_00 = next(r for r in base["results"] if r["army"] == 4 and r["type"] == 0)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for name in ("NORWIND.EXE", *(f"ARMY__0{i}.DAT" for i in range(6)), *(f"ARMY__0{i}.WRK" for i in range(6))):
                shutil.copy2(GAME_DIR / name, tmp_dir / name)
            wrk = bytearray((tmp_dir / "ARMY__04.WRK").read_bytes())
            # Mutate immediate inside ARMY__04.WRK effect 0x00 (0x00A0..0x00D3)
            for idx in range(0x00A0, 0x00D3):
                if wrk[idx] == 0x01:
                    wrk[idx] = 0x02
                    break
            (tmp_dir / "ARMY__04.WRK").write_bytes(wrk)
            mutated = g57.build_report(tmp_dir)
            mut_a4_00 = next(r for r in mutated["results"] if r["army"] == 4 and r["type"] == 0)
            self.assertNotEqual(base_a4_00["trace_sha256"], mut_a4_00["trace_sha256"])

    def test_sabotage_disabled_child_spawn_is_detected(self) -> None:
        base = g57.build_report(GAME_DIR)
        sabotaged = g57.build_report(GAME_DIR, force_disable_child_spawn=True)
        for army, et in ((1, 0x01), (3, 0x14)):
            b = next(r for r in base["results"] if r["army"] == army and r["type"] == et)
            s = next(r for r in sabotaged["results"] if r["army"] == army and r["type"] == et)
            self.assertGreaterEqual(b["max_live_children"], 1)
            self.assertEqual(s["max_live_children"], 0)
            self.assertNotEqual(b["trace_sha256"], s["trace_sha256"])


if __name__ == "__main__":
    unittest.main()
