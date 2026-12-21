"""G63 tests: campaign route audit freshness, grid checks, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_route_audit as audit  # noqa: E402


class CampaignRouteAuditTest(unittest.TestCase):
    def test_report_matches_tool_output(self) -> None:
        self.assertTrue(audit.OUT_DOC.exists())
        self.assertEqual(audit.OUT_DOC.read_text(encoding="utf-8"), audit.render_report())

    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_episode_cross_check_and_map10_placeof_mismatch(self) -> None:
        cross = audit._cross_check_original_episodes()
        self.assertEqual(len(cross), 3)
        for name, ok, msg in cross:
            self.assertTrue(ok, f"{name}: {msg}")

        game = audit._build_episode_info("game_epi.json")
        self.assertEqual((game["cols"], game["rows"]), (4, 3))
        self.assertEqual(audit._place_of_port(game["maps"], 10), (3, 0))
        self.assertEqual(game["maps"][1][3], 10)
        self.assertEqual(game["maps"][2][3], 10)

        by_hero = {p["name"]: audit._bfs_to_map10(game["maps"], p["place"])[0] for p in game["participants"]}
        self.assertEqual(by_hero["Олег"], 3)
        self.assertEqual(by_hero["Игорь"], 3)
        self.assertEqual(by_hero["Эйрик"], 1)

    def test_edge_walkability_covers_all_12_maps(self) -> None:
        self.assertEqual(sorted(audit.MAP_FILES), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22])
        stats = audit._edge_exit_counts(1)
        for d in ("N", "E", "S", "W"):
            open_n, total = stats[d]
            self.assertEqual(total, 128)
            self.assertGreaterEqual(open_n, 0)
            self.assertLessEqual(open_n, total)

    def test_sabotage_detects_tampered_grid(self) -> None:
        orig_builder = audit._build_episode_info

        def fake_builder(fn: str):
            if fn == "game_epi.json":
                info = orig_builder(fn)
                info["maps"][0][3] = 99
                return info
            return orig_builder(fn)

        with mock.patch.object(audit, "_build_episode_info", side_effect=fake_builder):
            tampered = audit.render_report()
        self.assertNotEqual(tampered, audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
