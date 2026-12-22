"""G73 tests: 12-map occupancy SHA-256 verification, zero ghost barriers post-#972, and sabotage detection."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import occupancy_barriers_audit as audit  # noqa: E402


class OccupancyBarriersAuditTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = audit.analyze_all()

    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_all_12_maps_match_expected_occupancy_sha256(self) -> None:
        self.assertTrue(self.data["all_sha_ok"])
        self.assertEqual(len(self.data["maps"]), 12)
        self.assertEqual(self.data["barriers"], [])
        self.assertEqual(self.data["separate_plane1"], [])
        # Phantom on map 1 (13, 29) is the sole object with +0x14 & 0x40
        self.assertEqual(len(self.data["deferred_objs"]), 1)
        ph = self.data["deferred_objs"][0]
        self.assertEqual((ph["map"], ph["cell_x"], ph["cell_y"], ph["plane"]), (1, 13, 29, 1))
        self.assertEqual(ph["loader"], "actors:phantom")

    def test_sabotage_detects_unloaded_phantom_barrier(self) -> None:
        tampered = audit.analyze_all(override_map1_phantom=True)
        self.assertEqual(len(tampered["barriers"]), 1)
        b = tampered["barriers"][0]
        self.assertEqual((b["map"], b["cell_x"], b["cell_y"], b["loader"]), (1, 13, 29, "NONE"))
        self.assertNotEqual(audit.render_report(tampered), audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
