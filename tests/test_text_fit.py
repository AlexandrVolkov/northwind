"""G162 tests: verify text-fit audit fixture, report cleanliness, and real code/data sabotages."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import text_fit_audit as audit  # noqa: E402


def _stage_tracked_copy(tmp_root: Path) -> None:
    """Copy all tracked sources + fixture + doc into tmp_root for real sabotage tests."""
    for rel in audit.TRACKED_SOURCES:
        src = ROOT / rel
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    for rel in ("tests/fixtures/text-fit.json", "docs/text-fit.md"):
        dst = tmp_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)


class TestTextFit(unittest.TestCase):
    def test_check_passes_offline_and_live(self) -> None:
        errs_offline = audit.check_audit(ROOT, game_dir=None)
        self.assertEqual(errs_offline, [], f"text_fit_audit offline --check failed: {errs_offline}")

        env = os.environ.get("NORTHWIND_GAME", "").strip()
        if env and (Path(env) / "NORWIND.EXE").is_file():
            errs_live = audit.check_audit(ROOT, game_dir=Path(env))
            self.assertEqual(errs_live, [], f"text_fit_audit live --check failed: {errs_live}")

    def test_doc_has_no_constant_columns_or_tmp_paths(self) -> None:
        doc = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", doc)
        fix_txt = audit.FIXTURE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", fix_txt)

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
        s = data["summary"]
        self.assertEqual(s["dialogs_measured"], 180)
        self.assertEqual(s["campaign_text_diffs"], 0)
        self.assertEqual(s["original_latin_homoglyphs"], 12)
        self.assertGreaterEqual(s["fit_overflows"], 7)
        self.assertGreaterEqual(s["new_typos_count"], 6)
        self.assertEqual(s["fit_issues_total"], len(data["issues"]))
        self.assertEqual(s["port_surfaces"], len(data["port_surfaces"]))
        self.assertEqual(s["remake_surfaces"], len(data["remake_surfaces"]))

        # Verify all 6 panel scale entries (80/100/120% across 16:9 and 4:3)
        pairs = {(sc["aspect"], sc["panel_pct"]) for sc in data["panel_scales"]}
        self.assertEqual(len(pairs), 6)
        self.assertEqual({sc["panel_pct"] for sc in data["panel_scales"]}, {80, 100, 120})

        # Every tracked source file must exist
        for rel in audit.TRACKED_SOURCES:
            self.assertTrue((ROOT / rel).is_file(), f"Missing tracked source: {rel}")

    def test_sabotage_1_tamper_lab_rect_width_in_csharp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            p = tmp / "scripts" / "OriginalHud.cs"
            orig = p.read_text(encoding="utf-8")
            mutated, n = re.subn(
                r"(LabRowRect\(int k\)\s*=>\s*new\([^,]+,\s*[^,]+,\s*)198(,\s*\d+\))",
                r"\g<1>320\g<2>",
                orig,
            )
            self.assertEqual(n, 1, "Expected to mutate LabRowRect width 198 -> 320")
            p.write_text(mutated, encoding="utf-8")

            fresh = audit.build_audit(tmp)
            self.assertFalse(any(it["id"] == "F01" for it in fresh["issues"]))
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/text-fit.json", tmp / "docs/text-fit.md")
            self.assertTrue(any("issues list mismatch" in e for e in errs), f"Unexpected errs: {errs}")

    def test_sabotage_2_tamper_skill_typo_in_csharp(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            p = tmp / "remake" / "SkillCommands.cs"
            orig = p.read_text(encoding="utf-8")
            self.assertIn("Сначала нужен", orig)
            p.write_text(orig.replace("Сначала нужен", "Сначала нужна", 1), encoding="utf-8")

            fresh = audit.build_audit(tmp)
            self.assertFalse(any(t["id"] == "T01" for t in fresh["new_typos"]))
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/text-fit.json", tmp / "docs/text-fit.md")
            self.assertTrue(any("new_typos mismatch" in e for e in errs), f"Unexpected errs: {errs}")

    def test_sabotage_3_tamper_dialog_string_in_data(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            p = tmp / "data" / "strings.json"
            st = json.loads(p.read_text(encoding="utf-8"))
            hit = False
            for entry in st["strings"]:
                if entry["source"] == "LE:3" and int(entry["offset"]) == 0x1CB7:
                    entry["text"] = entry["text"] + "!!!"
                    hit = True
                    break
            self.assertTrue(hit, "LE:3 0x1CB7 entry not found in data/strings.json")
            p.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")

            env = os.environ.get("NORTHWIND_GAME", "").strip()
            game_dir = Path(env) if env and (Path(env) / "NORWIND.EXE").is_file() else None
            fresh = audit.build_audit(tmp, game_dir=game_dir)
            self.assertGreater(fresh["dialogs"]["widest_max_hero"][0]["width_px"], 441)
            if game_dir is not None:
                self.assertGreater(fresh["summary"]["campaign_text_diffs"], 0)
            errs = audit.check_audit(tmp, tmp / "tests/fixtures/text-fit.json", tmp / "docs/text-fit.md", game_dir=game_dir)
            self.assertTrue(errs, "Audit failed to detect mutated LE:3 dialog text in data/strings.json")
            if game_dir is not None:
                self.assertTrue(any("campaign_texts" in e for e in errs), f"Unexpected live errs: {errs}")

    def test_sabotage_4_tamper_markdown_doc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_tracked_copy(tmp)
            doc_p = tmp / "docs" / "text-fit.md"
            orig = doc_p.read_text(encoding="utf-8")
            self.assertIn("**+93 пкс**", orig)
            doc_p.write_text(orig.replace("**+93 пкс**", "**+0 пкс**", 1), encoding="utf-8")

            errs = audit.check_audit(tmp, tmp / "tests/fixtures/text-fit.json", doc_p)
            self.assertTrue(any("docs/text-fit.md differs" in e for e in errs), f"Unexpected errs: {errs}")


if __name__ == "__main__":
    unittest.main()
