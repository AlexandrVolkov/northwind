"""Tests for G166 (docs/target-choice.md and tools/target_choice_audit.py)."""
from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import target_choice_audit as audit


def _parse_markdown_tables(text: str) -> list[list[list[str]]]:
    tables: list[list[list[str]]] = []
    cur: list[list[str]] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(set(c) <= {"-", ":"} and c for c in cells):
                continue
            cur.append(cells)
        else:
            if cur:
                tables.append(cur)
                cur = []
    if cur:
        tables.append(cur)
    return tables


def _copy_sources(dst: pathlib.Path) -> pathlib.Path:
    shutil.copytree(REPO / "scripts", dst / "scripts")
    shutil.copytree(REPO / "remake", dst / "remake")
    return dst


class TargetChoiceAuditTests(unittest.TestCase):
    def test_doc_in_sync_and_clean(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)
        text = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", text)
        tables = _parse_markdown_tables(text)
        self.assertGreaterEqual(len(tables), 1)
        for t_idx, table in enumerate(tables):
            header, data = table[0], table[1:]
            self.assertGreater(len(data), 1)
            for c_idx in range(len(header)):
                vals = {row[c_idx] for row in data}
                self.assertGreater(
                    len(vals),
                    1,
                    f"table {t_idx} column {header[c_idx]!r} is constant ({vals})",
                )

    def test_named_targeting_sites_exist(self) -> None:
        res = audit.run_audit(REPO)
        for key in (
            "FindEnemy",
            "Attackable",
            "Overlooked",
            "AttackMoveIsFoe",
            "OrderChainPatrol",
            "HoldKeepPlace",
            "StepVolley",
            "GrapeshotCrowd",
            "PierceOn",
            "StepArsonist",
            "StepTowerKind",
            "GoOnRetreating",
            "ImprovedAiTargets",
            "OriginalAiNearest",
        ):
            self.assertIn(key, res.sites)

    def test_sabotage_fixing_volley_changes_audit_and_doc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            skills = root / "scripts" / "SkirmishSkills.cs"
            orig = skills.read_text(encoding="utf-8")
            mutated = orig.replace(
                "if (Find(archer.VolleyAt) is not { Alive: true } target || Far(archer.Cell, target.Cell) > archer.Parameters[0x72] + 2)",
                "if (Find(archer.VolleyAt) is not { Alive: true } target || !Foe(archer.Record[3], target) || Far(archer.Cell, target.Cell) > archer.Parameters[0x72] + 2)",
                1,
            )
            self.assertNotEqual(orig, mutated)
            skills.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(res.predicates["volley_checks_war_or_overlooked"])
            self.assertNotEqual(audit.render_doc(res), audit.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_fixing_improved_ai_standing_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            imp = root / "scripts" / "SkirmishImprovedAi.cs"
            orig = imp.read_text(encoding="utf-8")
            mutated = orig.replace("a.Alive && foes.Contains", "a.Standing && !HiddenFrom(a, slot) && foes.Contains", 1)
            self.assertNotEqual(orig, mutated)
            imp.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(res.predicates["improved_ai_checks_standing"])
            self.assertTrue(res.predicates["improved_ai_checks_hidden_from"])
            self.assertNotEqual(audit.render_doc(res), audit.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_fixing_skill_foe_hidden_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            skills = root / "scripts" / "SkirmishSkills.cs"
            orig = skills.read_text(encoding="utf-8")
            mutated = orig.replace(
                "!Overlooked((byte)owner, null, foe);",
                "!Overlooked((byte)owner, null, foe) && !HiddenFrom(foe, owner);",
                1,
            )
            self.assertNotEqual(orig, mutated)
            skills.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertTrue(res.predicates["skill_foe_checks_hidden_from"])


if __name__ == "__main__":
    unittest.main()
