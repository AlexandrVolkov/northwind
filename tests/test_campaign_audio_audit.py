"""G65 tests: campaign audio audit freshness, live track checks, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import campaign_audio_audit as audit  # noqa: E402


class CampaignAudioAuditTest(unittest.TestCase):
    def test_report_matches_tool_output(self) -> None:
        self.assertTrue(audit.OUT_DOC.exists())
        self.assertEqual(audit.OUT_DOC.read_text(encoding="utf-8"), audit.render_report())

    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_menu_tracks_and_map_banks(self) -> None:
        tracks = audit._parse_menu_music_tracks()
        self.assertEqual(tracks.get("History"), 0)
        self.assertEqual(tracks.get("Main"), 5)
        self.assertEqual(tracks.get("Loading"), 5)
        self.assertEqual(tracks.get("Defeat"), 3)
        self.assertEqual(tracks.get("Victory"), 4)

        scenes = audit._load_json(ROOT / "data" / "original_audio_scenes.json")
        self.assertEqual([int(c["sound"]) for c in scenes["ambient_channels"]], audit.AMBIENT_SOUNDS)

        banks = audit._sound_bank_wav_counts()
        rows = audit._map_audio_rows(banks)
        self.assertEqual(len(rows), 12)
        for r in rows:
            self.assertEqual(r["missing_banks"], [], f"map {r['map']} missing WAV banks")

    def test_sabotage_detects_changed_track_and_switches(self) -> None:
        tracks = audit._parse_menu_music_tracks()
        tracks["Victory"] = 99
        with mock.patch.object(audit, "_parse_menu_music_tracks", return_value=tracks):
            tampered = audit.render_report()
        self.assertNotEqual(tampered, audit.OUT_DOC.read_text(encoding="utf-8"))

        with mock.patch.object(audit, "_ambient_switches_hardcoded", return_value=False):
            tampered2 = audit.render_report()
        self.assertNotEqual(tampered2, audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
