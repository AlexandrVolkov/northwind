import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import discrepancy_index as di
import docs_link_audit

DOC_PATH = ROOT / "docs" / "discrepancy-index.md"


class DiscrepancyIndexTests(unittest.TestCase):
    def test_synthetic_docs_scripts_grouping_and_closed_candidate_sabotage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "docs").mkdir()
            (tmp_root / "scripts").mkdir()

            doc = tmp_root / "docs" / "sample.md"
            doc.write_text(
                "\n".join(
                    [
                        "# Тест",
                        "",
                        "## Маршрут 7FA7",
                        "Есть расхождение в 7FA7: шаг не сверено на границе.",
                        "",
                        "## Обновление 19.12 (#901)",
                        "В #901 поведение 7FA7 исправлено и совпало с оригиналом.",
                        "",
                        "## Звук",
                        "Допущение по громкости микшера (not verified).",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            cs = tmp_root / "scripts" / "FakeCombat.cs"
            cs.write_text(
                "public class FakeCombat {\n  // TODO: assumed swing delay\n  public void Step() {}\n}\n",
                encoding="utf-8",
            )

            hits, _ = di.scan_repo(tmp_root / "docs", tmp_root / "scripts", tmp_root)
            self.assertEqual(len(hits), 3)
            by_file = {(h.rel_path, h.line_no): h for h in hits}
            self.assertEqual(by_file[("docs/sample.md", 4)].subsystem, "маршрут")
            self.assertTrue(by_file[("docs/sample.md", 4)].closed_candidate)
            self.assertEqual(by_file[("docs/sample.md", 10)].subsystem, "звук")
            self.assertFalse(by_file[("docs/sample.md", 10)].closed_candidate)
            self.assertEqual(by_file[("scripts/FakeCombat.cs", 2)].subsystem, "бой")

            # Sabotage: adding a new undocumented 'догадка' in docs must increase hit count
            doc.write_text(doc.read_text(encoding="utf-8") + "\n## ИИ\nЭто догадка по отряду.\n", encoding="utf-8")
            sab_hits, _ = di.scan_repo(tmp_root / "docs", tmp_root / "scripts", tmp_root)
            self.assertEqual(len(sab_hits), 4)
            new_doc_hit = [h for h in sab_hits if h.rel_path == "docs/sample.md"][-1]
            self.assertEqual(new_doc_hit.subsystem, "ИИ")

    def test_report_is_up_to_date(self) -> None:
        hits, skipped = di.scan_repo(di.DOCS_DIR, di.SCRIPTS_DIR, ROOT)
        self.assertGreater(len(hits), 0)
        rendered = di.render_markdown(hits, skipped)
        actual = DOC_PATH.read_text(encoding="utf-8")
        # Substantive check without volatile line numbers or counts
        # (exact byte-for-byte check lives in `tools/discrepancy_index.py --check`):
        # tool runs cleanly and all subsystem headings are present in both rendered and committed reports.
        for subsystem in ("бой", "маршрут", "рабочие", "ИИ", "кампания", "интерфейс", "звук"):
            self.assertIn(f"### {subsystem}", rendered)
            self.assertIn(f"### {subsystem}", actual)

    def test_doc_has_no_broken_links_or_refs(self) -> None:
        issues = docs_link_audit.audit_docs(doc_files=[DOC_PATH])
        self.assertEqual(issues, [], f"Broken links in docs/discrepancy-index.md: {issues}")


if __name__ == "__main__":
    unittest.main()
