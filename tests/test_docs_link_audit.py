import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import docs_link_audit as dla


class DocsLinkAuditTests(unittest.TestCase):
    def test_synthetic_document_all_checks_and_sabotage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "docs").mkdir()
            (tmp_root / "scripts").mkdir()
            (tmp_root / "tools").mkdir()
            (tmp_root / "tests").mkdir()

            (tmp_root / "scripts" / "Real.cs").write_text("// ok\n", encoding="utf-8")
            (tmp_root / "tools" / "real_tool.py").write_text("# ok\n", encoding="utf-8")
            (tmp_root / "tests" / "TestRunner.tscn").write_text("[gd_scene]\n", encoding="utf-8")
            (tmp_root / "tests" / "TestRunner.cs").write_text(
                'switch (mode) { case "simulation": break; case "skirmish-ai": break; }\n',
                encoding="utf-8",
            )
            (tmp_root / "docs" / "target.md").write_text(
                "# Главный заголовок\n\n## Шаблон записи в gemini-log.md\n\nТекст.\n",
                encoding="utf-8",
            )

            # 1. Clean synthetic document -> 0 issues
            sample_doc = tmp_root / "docs" / "sample.md"
            clean_text = "\n".join(
                [
                    "# Проверка",
                    "",
                    "См. [цель](target.md#шаблон-записи-в-gemini-logmd), файл `scripts/Real.cs` и `tools/real_tool.py`.",
                    "Запуск: `godot --headless --path . tests/TestRunner.tscn -- simulation`.",
                    "Шаблонные пути игнорируются: `scripts/Skirmish*.cs`, `tests/test_*.py`.",
                    "",
                ]
            )
            sample_doc.write_text(clean_text, encoding="utf-8")
            clean_issues = dla.audit_docs(tmp_root / "docs", tmp_root, tmp_root / "tests" / "TestRunner.cs")
            self.assertEqual(clean_issues, [])

            # 2. Sabotage synthetic document with one error of each kind -> all 4 caught
            broken_text = clean_text + "\n".join(
                [
                    "[битая ссылка](no-such-doc.md)",
                    "[битый якорь](target.md#несуществующий-якорь)",
                    "Упоминание несуществующего файла: `scripts/Ghost.cs` и `tools/missing_tool.py`.",
                    "Запуск несуществующего режима: `godot --headless --path . tests/TestRunner.tscn -- bogus-mode`.",
                    "",
                ]
            )
            sample_doc.write_text(broken_text, encoding="utf-8")
            issues = dla.audit_docs(tmp_root / "docs", tmp_root, tmp_root / "tests" / "TestRunner.cs")
            kinds_targets = {(i.kind, i.target) for i in issues}
            self.assertIn(("broken_link", "no-such-doc.md"), kinds_targets)
            self.assertIn(("broken_anchor", "target.md#несуществующий-якорь"), kinds_targets)
            self.assertIn(("missing_code_ref", "scripts/Ghost.cs"), kinds_targets)
            self.assertIn(("missing_code_ref", "tools/missing_tool.py"), kinds_targets)
            self.assertIn(("unknown_runner_mode", "bogus-mode"), kinds_targets)

    def test_gemini_docs_have_no_broken_links_or_modes(self) -> None:
        gemini_docs = [
            ROOT / "docs" / name
            for name in (
                "scenario-load-audit.md",
                "adapter-registry.md",
                "annotation-audit.md",
                "atlas-coverage-audit.md",
                "sprite-anchor-audit.md",
                "le2-references.md",
                "c78-le2.md",
            )
        ]
        issues = dla.audit_docs(dla.DOCS_DIR, ROOT, dla.TEST_RUNNER_PATH, doc_files=gemini_docs)
        self.assertEqual(issues, [], f"Issues in Gemini docs: {issues}")


if __name__ == "__main__":
    unittest.main()
