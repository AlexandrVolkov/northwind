"""Tests for G169: Credits screen («От авторов») specification and Unicorn oracle."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import unittest

REPO = pathlib.Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import credits_screen_oracle as oracle  # noqa: E402

DATA_PATH = REPO / "data" / "credits.json"
DOC_PATH = REPO / "docs" / "credits-layout.md"
EXPECTED_CLICKS = ["1C7F8", "1C90D", "1C937", "1C94C", "1C9F7", "1CA44"]
EXPECTED_RULE_SEQ = [297, 298, 299, 300, 301, 302, 303, 304, 305, 306, 305]


def _find_game_dir() -> pathlib.Path | None:
    env_path = os.environ.get("NORTHWIND_GAME")
    if env_path:
        p = pathlib.Path(env_path)
        if (p / "NORWIND.EXE").exists():
            return p
    return None


def _parse_markdown_tables(text: str) -> list[list[list[str]]]:
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            current.append(cells)
        else:
            if len(current) >= 3:
                tables.append(current)
            current = []
    if len(current) >= 3:
        tables.append(current)
    return tables


class CreditsScreenTests(unittest.TestCase):
    def test_oracle_check_cli_matches_committed_files(self) -> None:
        cmd = [sys.executable, str(TOOLS / "credits_screen_oracle.py"), "--check"]
        res = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, f"stdout:\n{res.stdout}\nstderr:\n{res.stderr}")

        game = _find_game_dir()
        if game is not None:
            cmd_live = [sys.executable, str(TOOLS / "credits_screen_oracle.py"), "--game", str(game), "--check"]
            res_live = subprocess.run(cmd_live, cwd=REPO, capture_output=True, text=True)
            self.assertEqual(res_live.returncode, 0, f"stdout:\n{res_live.stdout}\nstderr:\n{res_live.stderr}")
            self.assertIn("Unicorn-verified", res_live.stdout)

    def test_credits_json_schema_assets_and_sanitation(self) -> None:
        raw_json = DATA_PATH.read_text(encoding="utf-8")
        raw_doc = DOC_PATH.read_text(encoding="utf-8")
        self.assertIn(oracle.G169_MARKER, raw_doc)
        g169_section = raw_doc.split(oracle.G169_MARKER, 1)[1]

        self.assertNotIn("/tmp/", raw_json)
        self.assertNotIn("/tmp/", g169_section)
        self.assertNotIn("source_sha256", raw_json)

        spec = json.loads(raw_json)
        self.assertEqual(spec["entry_address"], "LE:1 1C4B5")
        self.assertEqual(spec["screen"]["width"], 640)
        self.assertEqual(spec["screen"]["height"], 480)
        self.assertEqual(spec["screen"]["content_rect"], [224, 90, 320, 180])
        self.assertEqual(spec["screen"]["hit_test_rule"], "strict_interior")

        # Timing tolerances (independent of float formatting/library versions)
        timing = spec["timing"]
        self.assertAlmostEqual(timing["timer_hz"], 1193182.0 / 16384.0, delta=0.01)
        self.assertAlmostEqual(timing["tick_ms"], 1000.0 / (1193182.0 / 16384.0), delta=0.05)
        self.assertEqual(timing["fade_retraces"], 64)
        self.assertEqual(timing["cursor_step_ticks"], 4)
        self.assertEqual(timing["widget_anim_step_ticks"], 3)
        self.assertEqual(timing["video_step_ticks"], 5)
        self.assertEqual(timing["page_arrow_delay_ticks"], 5)

        # Music continues from main menu; 6 click sites play MENU.FX #1
        self.assertFalse(spec["audio"]["music"]["changes_track"])
        self.assertEqual(spec["audio"]["music"]["continues_from_main_menu"]["sound"], 5)
        self.assertFalse(spec["audio"]["music"]["video_has_audio"])
        self.assertEqual(spec["audio"]["click_sound"]["sound"], 1)
        self.assertEqual([c["address"] for c in spec["audio"]["six_click_sites"]], EXPECTED_CLICKS)

        # 6 widgets + all referenced assets exist on disk
        widgets = spec["widgets"]
        self.assertEqual(
            [w["id"] for w in widgets],
            ["authors_video", "demo", "rules", "exit", "rules_prev", "rules_next"],
        )
        for w in widgets:
            self.assertEqual(len(w["rect"]), 4)
            for rel in w["frames"]["assets"]:
                self.assertTrue((REPO / rel).is_file(), f"Missing widget asset: {rel}")

        # Background, video, and 10 rule page assets exist on disk
        self.assertTrue((REPO / spec["screen"]["background_asset"]).is_file())
        video = spec["modes"]["1_authors_video"]
        self.assertTrue((REPO / video["exported_asset"]).is_file())
        self.assertEqual(video["frames"], 795)
        self.assertAlmostEqual(video["duration_seconds"], 52.9947, delta=0.05)

        rules = spec["modes"]["3_rules"]
        self.assertEqual(rules["page_count"], 10)
        self.assertEqual([p["sprite"] for p in rules["pages"]], list(range(297, 307)))
        for p in rules["pages"]:
            self.assertTrue((REPO / p["asset"]).is_file(), f"Missing rule page asset: {p['asset']}")

        # Unicorn summary embedded in spec
        uv = spec["unicorn_verification"]
        self.assertEqual(uv["verified_click_sites"], EXPECTED_CLICKS)
        self.assertEqual(uv["verified_rule_sprites_sequence"], EXPECTED_RULE_SEQ)
        self.assertTrue(uv["exit_button_exits_in_one_click"])

    def test_doc_g169_section_tables_have_no_constant_columns(self) -> None:
        doc = DOC_PATH.read_text(encoding="utf-8")
        self.assertIn(oracle.G169_MARKER, doc)
        g169_section = doc.split(oracle.G169_MARKER, 1)[1]
        tables = _parse_markdown_tables(g169_section)
        self.assertGreaterEqual(len(tables), 2)
        for idx, table in enumerate(tables):
            header = table[0]
            rows = table[2:]
            self.assertGreaterEqual(len(rows), 2)
            for col_i, col_name in enumerate(header):
                values = {r[col_i] for r in rows}
                self.assertGreater(
                    len(values),
                    1,
                    f"Constant column {col_name!r} in G169 table #{idx + 1}: {values}",
                )

    def test_unicorn_live_scenarios_and_binary_sabotages(self) -> None:
        game = _find_game_dir()
        if game is None:
            self.skipTest("NORTHWIND_GAME not set or NORWIND.EXE missing")

        res = oracle.run_unicorn_scenarios(game)
        self.assertEqual(res["all_click_callers"], EXPECTED_CLICKS)
        self.assertEqual(res["drawn_rule_pages"], EXPECTED_RULE_SEQ)
        self.assertTrue(res["exit_button_exits_in_one_click"])

        # Demo launch flags
        self.assertEqual(res["demo"]["final_4168"], 1)
        self.assertEqual(res["demo"]["final_a0a7"], 0)
        self.assertEqual(res["demo"]["final_a0a9"], 0)
        self.assertIn("1C9F7", res["demo"]["clicks"])

        # Video natural end does NOT restore content_rect (leaves last frame visible)
        video_ops = [e["op"] for e in res["video"]["events"]]
        self.assertIn("smk_open", video_ops)
        self.assertEqual(video_ops.count("smk_next_frame"), 2)
        self.assertNotIn("smk_close", video_ops)
        video_content_restores = [
            e for e in res["video"]["events"]
            if e["op"] == "restore_rect" and e.get("rect") == [224, 90, 320, 180]
        ]
        self.assertEqual(video_content_restores, [])

        # Video cancelled via RMB closes SMK and restores content_rect at 1CBBC
        rmb_ops = [e["op"] for e in res["video_rmb"]["events"]]
        self.assertIn("smk_open", rmb_ops)
        self.assertIn("smk_close", rmb_ops)
        rmb_restores = [
            e for e in res["video_rmb"]["events"]
            if e["op"] == "restore_rect" and e.get("rect") == [224, 90, 320, 180]
        ]
        self.assertEqual(len(rmb_restores), 1)
        self.assertEqual(rmb_restores[0]["caller"], "1CBBC")

        # Sabotage 1: NOP out `mov word ptr [1C35], 1` (9 bytes at LE:1 1C918)
        # Exit button DD2F must no longer exit the entire Credits screen in one click.
        sab_exit = oracle.run_unicorn_scenarios(game, le1_patch=(0x1C918, b"\x90" * 9))
        self.assertFalse(
            sab_exit["exit_button_exits_in_one_click"],
            "Sabotage 1 failed: NOPing [1C35]=1 should prevent one-click exit via DD2F",
        )

        # Sabotage 2: change `cmp bl, 5` -> `cmp bl, 255` at LE:1 1C7EB in rules_next (1C6F7)
        # Rules pagination forward must stop completely and 1C7F8 click must disappear.
        sab_delay = oracle.run_unicorn_scenarios(game, le1_patch=(0x1C7EB, b"\xff"))
        self.assertEqual(
            sab_delay["drawn_rule_pages"],
            [297],
            "Sabotage 2 failed: 255-tick delay should prevent advancing past rule page 0",
        )
        self.assertNotIn("1C7F8", sab_delay["all_click_callers"])


if __name__ == "__main__":
    unittest.main()
