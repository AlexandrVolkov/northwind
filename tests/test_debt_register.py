"""G143 tests: verify debt register symbols against live scripts/*.cs without brittle full-text continuation.md diffs."""

from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import debt_register_audit as dra  # noqa: E402


class DebtRegisterTests(unittest.TestCase):
    def test_symbols_notes_and_tables_valid(self) -> None:
        errors = dra.verify_symbols_in_doc(ROOT)
        self.assertEqual(errors, [], f"Symbol verification errors: {errors}")

        doc_text = dra.DOC_PATH.read_text(encoding="utf-8")
        col_errors = dra.check_no_constant_columns(doc_text)
        self.assertEqual(col_errors, [], f"Constant column errors: {col_errors}")

        notes = dra.load_notes(ROOT)
        self.assertRegex(notes["updated"], r"^\d{4}-\d{2}-\d{2}$")
        parsed = dra.parse_doc_sections(doc_text)
        self.assertGreater(len(parsed["open_visible"]), 10)
        self.assertGreater(len(parsed["open_internal"]), 10)
        self.assertGreaterEqual(len(parsed["closed"]), 3)

    def test_continuation_text_edit_does_not_break_verification(self) -> None:
        """G143: edits to docs/continuation.md must not break the test as long as symbols match scripts/."""
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "docs").mkdir()
            (r / "data").mkdir()
            shutil.copy2(dra.DOC_PATH, r / "docs" / "debt-register.md")
            shutil.copy2(dra.NOTES_PATH, r / "data" / "debt_player_notes.json")
            (r / "docs" / "continuation.md").write_text("# Unrelated edit\nSome new notes.\n", encoding="utf-8")
            (r / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
            self.assertEqual(dra.verify_symbols_in_doc(r), [])

    def test_sabotage_removed_symbol_flips_to_closed_and_is_caught(self) -> None:
        """Real source sabotage: removing CatchUpWorld.System from scripts/ flips it to closed and fails verify."""
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "docs").mkdir()
            (r / "data").mkdir()
            (r / "scripts").mkdir()
            shutil.copy2(dra.DOC_PATH, r / "docs" / "debt-register.md")
            shutil.copy2(dra.NOTES_PATH, r / "data" / "debt_player_notes.json")
            shutil.copy2(ROOT / "docs" / "continuation.md", r / "docs" / "continuation.md")
            for cs in (ROOT / "scripts").glob("*.cs"):
                if cs.name == "SkirmishRevisit.cs":
                    txt = cs.read_text(encoding="utf-8")
                    mutated = re.sub(
                        r"/// <summary>1E740\(player, 1\):[\s\S]*?public void System\(byte army, byte mode\)\s*\{\s*\}",
                        "",
                        txt,
                    )
                    self.assertNotEqual(txt, mutated)
                    (r / "scripts" / cs.name).write_text(mutated, encoding="utf-8")
                else:
                    (r / "scripts" / cs.name).symlink_to(cs)

            # 1) Live symbol verification detects that CatchUpWorld.System is no longer in scripts/
            errs = dra.verify_symbols_in_doc(r)
            self.assertTrue(
                any("CatchUpWorld.System" in e for e in errs),
                f"Expected CatchUpWorld.System error after sabotage, got: {errs}",
            )

            # 2) Re-collecting marks CatchUpWorld.System as closed ("закрыта")
            data = dra.collect_entries(r, strict_notes=True, use_git=False)
            closed_syms = {it["symbol"] for it in data["closed"]}
            self.assertIn("CatchUpWorld.System", closed_syms)

    def test_sabotage_missing_curated_note_fails(self) -> None:
        """Rule 10: a live ADAPTER/DEBT symbol without a manual note in debt_player_notes.json must raise."""
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "docs").mkdir()
            (r / "data").mkdir()
            (r / "scripts").symlink_to(ROOT / "scripts", target_is_directory=True)
            shutil.copy2(ROOT / "docs" / "continuation.md", r / "docs" / "continuation.md")
            notes = json.loads(dra.NOTES_PATH.read_text(encoding="utf-8"))
            del notes["notes"]["Skirmish.ProvisionalGuidance"]
            (r / "data" / "debt_player_notes.json").write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                dra.collect_entries(r, strict_notes=True, use_git=False)


if __name__ == "__main__":
    unittest.main()
