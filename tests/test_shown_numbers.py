"""G161 tests: verify shown-numbers audit fixture, report cleanliness, and real code/data sabotages."""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import shown_numbers_audit as audit  # noqa: E402


def _stage_tracked_copy(tmp_root: Path) -> None:
    """Copy all tracked sources + fixture + doc into tmp_root for real sabotage tests."""
    for rel in audit.TRACKED_SOURCES:
        src = ROOT / rel
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for rel in ("tests/fixtures/shown-numbers.json", "docs/shown-numbers.md"):
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)


class TestShownNumbers(unittest.TestCase):
    def test_check_passes_cleanly(self) -> None:
        errs = audit.check_audit(ROOT)
        self.assertEqual(errs, [], f"shown_numbers_audit --check failed: {errs}")

    def test_doc_has_no_constant_columns_or_tmp_paths(self) -> None:
        doc = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", doc)
        fix_txt = audit.FIXTURE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", fix_txt)

        # Check every markdown table has zero constant columns
        lines = doc.splitlines()
        i = 0
        while i < len(lines):
            if lines[i].startswith("| ") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
                headers = [c.strip() for c in lines[i].strip("|").split("|")]
                rows = []
                j = i + 2
                while j < len(lines) and lines[j].startswith("| "):
                    rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                    j += 1
                if len(rows) >= 2:
                    for col_idx, col_name in enumerate(headers):
                        vals = {r[col_idx] for r in rows}
                        self.assertGreater(
                            len(vals),
                            1,
                            f"Constant column '{col_name}' with value {vals} in table starting line {i + 1}",
                        )
                i = j
            else:
                i += 1

    def test_fixture_invariants_and_sources(self) -> None:
        data = json.loads(audit.FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"]["total_entries"], len(data["port_rows"]) + len(data["remake_rows"]))
        self.assertEqual(data["summary"]["errors_total"], len(data["errors"]))
        self.assertGreaterEqual(data["summary"]["errors_bug"], 6)
        self.assertEqual(data["computed"]["towers"]["plain"], {"metal": 30, "wood": 180, "gold": 200, "people": 4})
        self.assertEqual(data["computed"]["towers"]["scout"], {"metal": 25, "wood": 170, "gold": 170, "people": 4})
        self.assertEqual(data["computed"]["towers"]["catapult"], {"metal": 35, "wood": 195, "gold": 200, "people": 4})
        self.assertEqual(data["computed"]["towers"]["ballista"], {"metal": 35, "wood": 195, "gold": 200, "people": 4})
        self.assertTrue(data["computed"]["construction_times"]["all_plus_one_interval"])

        # Every tracked source file must exist
        for rel in audit.TRACKED_SOURCES:
            self.assertTrue((ROOT / rel).is_file(), f"Missing tracked source: {rel}")

    def test_sabotage_1_tamper_fire_attack_in_csharp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            p = tmp / "scripts" / "OriginalFireRules.cs"
            p.write_text(p.read_text(encoding="utf-8").replace("Attack = 4;", "Attack = 10;"), encoding="utf-8")
            fresh = audit.build_audit(tmp)
            # With Attack = 10 matching DAT[0x71]=10, E01 disappears -> check_audit must fail!
            self.assertFalse(any(e["id"] == "E01" for e in fresh["errors"]))
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/shown-numbers.json", tmp / "docs/shown-numbers.md")
            self.assertTrue(errs, "Audit failed to detect mutated OriginalFireRules.Attack")

    def test_sabotage_2_tamper_tribute_cooldown_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            p = tmp / "scripts" / "SkirmishTribute.cs"
            p.write_text(p.read_text(encoding="utf-8").replace("TributeEvery = 10;", "TributeEvery = 12;"), encoding="utf-8")
            fresh = audit.build_audit(tmp)
            # Tooltip still says 10 while code says 12 -> E14 must be raised!
            self.assertTrue(any(e["id"] == "E14" for e in fresh["errors"]), "Audit did not raise E14 on TributeEvery drift")
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/shown-numbers.json", tmp / "docs/shown-numbers.md")
            self.assertTrue(errs)

    def test_sabotage_3_tamper_unit_numbers_tower_cost(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            p = tmp / "data" / "unit_numbers.json"
            un = json.loads(p.read_text(encoding="utf-8"))
            for e in un["entries"]:
                if e["id"] == "A2:13":
                    e["cost_upfront"]["gold"] = 250
            p.write_text(json.dumps(un, ensure_ascii=False), encoding="utf-8")
            fresh = audit.build_audit(tmp)
            self.assertEqual(fresh["computed"]["towers"]["plain"]["gold"], 250)
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/shown-numbers.json", tmp / "docs/shown-numbers.md")
            self.assertTrue(errs, "Audit failed to detect mutated tower cost in data/unit_numbers.json")

    def test_sabotage_4_tamper_markdown_doc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            doc_p = tmp / "docs" / "shown-numbers.md"
            doc_p.write_text(doc_p.read_text(encoding="utf-8").replace("нет (E07)", "да"), encoding="utf-8")
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/shown-numbers.json", doc_p)
            self.assertTrue(any("docs/shown-numbers.md differs" in e for e in errs))


if __name__ == "__main__":
    unittest.main()
