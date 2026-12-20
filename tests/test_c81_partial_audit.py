"""Tests for G20 (C81) LE:1 partial annotations audit and gm-c81-* verified annotations."""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import c81_partial_audit as audit  # noqa: E402


GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", ""))


class C81PartialAuditOfflineTests(unittest.TestCase):
    def test_fixture_and_doc_in_sync(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        doc = audit.DEFAULT_DOC.read_text(encoding="utf-8")
        self.assertEqual(doc, audit.render_markdown(fixture))

    def test_all_partial_regions_classified_and_gm_annotations_present(self) -> None:
        fixture = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(fixture["c75_unassigned"], [])
        self.assertTrue(fixture["c75_all_covered_by_ported"])
        self.assertEqual(fixture["non_c75_complete_count"], 11)
        self.assertEqual(fixture["non_c75_remaining_count"], 5)
        self.assertTrue(all(r["impl_exists"] and r["fixtures_exist"] for r in fixture["non_c75_regions"]))

        ann = json.loads(audit.ANNOTATIONS_PATH.read_text(encoding="utf-8"))
        gm_ids = {r["id"]: r for r in ann["regions"] if r["id"].startswith("gm-c81-")}
        self.assertEqual(len(gm_ids), 11)
        for gid, rec in gm_ids.items():
            self.assertEqual(rec["module"], "LE:1")
            self.assertEqual(rec["status"], "verified")
            self.assertEqual(rec["classification"], "code")
            for p in rec["evidence"] + rec["implementation"]:
                self.assertTrue((ROOT / p).is_file(), f"Missing path {p} in {gid}")


@unittest.skipUnless(
    GAME_DIR.is_dir() and (GAME_DIR / "NORWIND.EXE").is_file(),
    "NORTHWIND_GAME directory with NORWIND.EXE not set",
)
class C81PartialAuditLiveTests(unittest.TestCase):
    def test_live_regeneration_matches_fixture(self) -> None:
        expected = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))
        actual = audit.generate(GAME_DIR)
        # Compare immutable EXE/Unicorn digests so future annotations.json progress does not break unittest
        # (exact full snapshot check lives in `tools/c81_partial_audit.py --game ... --check`).
        self.assertEqual(actual["format_version"], expected["format_version"])
        self.assertEqual(actual["unicorn_checks"], expected["unicorn_checks"])

    def test_sabotage_mutating_63cb_changes_digest(self) -> None:
        """Replacing 63CB entry with RET must alter the 63CB_health_gauge digest."""
        from verify_campaign_marks import BASE, machine
        import struct

        expected_sha = json.loads(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"))["unicorn_checks"]["63CB_health_gauge"]["sha256"]
        cpu = machine(GAME_DIR)
        cpu.mem_map(0x160000, 0x200000)
        cpu.mem_write(BASE + 0x63CB, b"\xC3")  # Sabotage 63CB -> immediate RET
        pool_addr, wid_addr = 0x200000, 0x220000
        import hashlib
        h = hashlib.sha256()
        for max_hp in (10, 50, 127):
            for cur_hp in (-5, 0, 1, 3, 5, 10, 25, 50, 127):
                if cur_hp > max_hp:
                    continue
                u = bytearray(54)
                u[0], u[0x19] = 2, cur_hp & 0xFF
                cpu.mem_write(pool_addr + 0x40, bytes(u))
                cpu.mem_write(0x1969, struct.pack("<I", pool_addr + 0x40))
                w = bytearray(30)
                w[0x14] = 0xFF
                w[0x15] = max_hp
                cpu.mem_write(wid_addr, bytes(w))
                audit._call(cpu, BASE + 0x63CB, esi=wid_addr)
                h.update(bytes([max_hp, cur_hp & 0xFF]) + bytes(cpu.mem_read(wid_addr, 30)))
        self.assertNotEqual(h.hexdigest(), expected_sha)


if __name__ == "__main__":
    unittest.main()
