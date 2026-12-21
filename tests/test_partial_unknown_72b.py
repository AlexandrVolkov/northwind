"""G51 tests: 72 B unknown partial audit freshness and sabotage detection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import partial_unknown_72b_audit as audit  # noqa: E402

GAME_DIR = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))


@unittest.skipUnless((GAME_DIR / "NORWIND.EXE").is_file(), "NORTHWIND_GAME is not available")
class PartialUnknown72bTest(unittest.TestCase):
    def test_fixture_and_doc_are_fresh(self) -> None:
        report = audit.build_report(GAME_DIR)
        expected_fixture = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        expected_doc = audit.render_markdown(report)

        self.assertEqual(audit.DEFAULT_FIXTURE.read_text(encoding="utf-8"), expected_fixture)
        self.assertEqual(audit.DEFAULT_DOC.read_text(encoding="utf-8"), expected_doc)
        self.assertEqual(report["total_unknown_partial_bytes"], 0)
        self.assertEqual(report["partial_doc_unknown_bytes"], 72)
        self.assertEqual(report["header_tables_count"], 11)
        self.assertEqual(report["header_tables_fs49_count"], 9)
        self.assertEqual(report["unknown_regions"], [])
        self.assertTrue(all(t["header_byte6"] == 0x80 for t in report["header_tables"]))
        self.assertIn("## Что сделать Claude", expected_doc)

    def test_sabotage_reintroduced_unknown_overlap_is_detected(self) -> None:
        coverage = json.loads(audit.COVERAGE_PATH.read_text(encoding="utf-8"))
        for mod in coverage["modules"]:
            if mod["module"] == "ARMY__02.WRK":
                for reg in mod["regions"]:
                    if reg["start"] == 545 and reg["end"] == 593:
                        reg["classification"] = "unknown"
                        reg["claims"] = ["castle-production-table", "army__02-building-fe"]
        with tempfile.TemporaryDirectory() as tmp:
            cov_path = Path(tmp) / "assembly-coverage.json"
            cov_path.write_text(json.dumps(coverage), encoding="utf-8")
            report = audit.build_report(GAME_DIR, coverage_path=cov_path)
            self.assertEqual(report["total_unknown_partial_bytes"], 48)
            self.assertEqual(report["unknown_regions"][0]["root_cause"], "mixed_code_and_data_claims")

    def test_sabotage_corrupted_header_byte_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for name in ("NORWIND.EXE", "ARMY__01.WRK", "ARMY__02.WRK"):
                data = bytearray((GAME_DIR / name).read_bytes())
                if name == "ARMY__02.WRK":
                    data[0x0221 + 6] = 0x81  # break 0x80 header tag
                (tmp_dir / name).write_bytes(data)
            report = audit.build_report(tmp_dir)
            self.assertLess(report["header_tables_count"], 11)

    def test_sabotage_corrupted_le1_instruction_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for name in ("NORWIND.EXE", "ARMY__01.WRK", "ARMY__02.WRK"):
                data = bytearray((GAME_DIR / name).read_bytes())
                if name == "NORWIND.EXE":
                    # Flip byte inside LE:1 58DB (mov ah, [edx+6])
                    idx = data.find(bytes.fromhex("8a620683c207e80e4d0000"))
                    self.assertGreater(idx, 0)
                    data[idx + 2] = 0x05
                (tmp_dir / name).write_bytes(data)
            with self.assertRaises(ValueError):
                audit.build_report(tmp_dir)


if __name__ == "__main__":
    unittest.main()
