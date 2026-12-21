"""G70 tests: A758 recruit allocation on maps 3, 6, 10 in Unicorn, freshness, and sabotage."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import recruits_no_militia_audit as audit  # noqa: E402


class RecruitsNoMilitiaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fx = json.loads(audit.OUT_FIXTURE.read_text(encoding="utf-8"))

    def test_check_cli_matches_unicorn(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_60_cases_and_exact_field_provenance(self) -> None:
        self.assertEqual(self.fx["case_count"], 60)
        self.assertEqual([s["map"] for s in self.fx["scenarios"]], [3, 6, 10])
        for c in self.fx["cases"]:
            rec = bytes.fromhex(c["rec_hex"])
            self.assertEqual(rec[0], c["army"])
            self.assertEqual(rec[3], c["owner"])
            self.assertEqual(rec[0x0E], c["tmpl"])
            self.assertEqual(rec[0x0D], c["layer"])
            self.assertEqual(rec[0x14], 0x80)
            self.assertEqual(rec[0x19], c["hp"])
            self.assertEqual(rec[0x1A], c["hp"])
            self.assertEqual(rec[0x20], 0xFF)
            self.assertEqual(int.from_bytes(rec[1:3], "little"), c["frame"])
            self.assertEqual(int.from_bytes(rec[4:8], "little"), c["x"])
            self.assertEqual(int.from_bytes(rec[8:12], "little"), c["y"])
            self.assertEqual(len(c["init_calls"]), 1)

    def test_sabotage_mutating_dat_hp_changes_sha256(self) -> None:
        tpls = audit._load_army02_templates()
        militia = bytearray.fromhex(tpls[0]["raw_record_hex"])
        militia[0x45] ^= 1
        tampered = audit._build_cases(audit.DEFAULT_GAME, {0: bytes(militia)})
        self.assertNotEqual(tampered["sha256"], self.fx["sha256"])


if __name__ == "__main__":
    unittest.main()
