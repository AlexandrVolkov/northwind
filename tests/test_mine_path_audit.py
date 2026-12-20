import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import docs_link_audit
import mine_path_audit as mpa

DOC_PATH = ROOT / "docs" / "mine-path-audit.md"


class MinePathAuditTests(unittest.TestCase):
    def test_report_is_up_to_date_and_all_cs_anchors_resolve(self) -> None:
        rows = mpa.build_rows(ROOT)
        self.assertEqual(len(rows), len(mpa.MINE_COMPONENTS))
        for r in rows:
            self.assertIsNotNone(r["cs_line"], f"Unresolved C# anchor: {r['cs_file']} / {r['cs_label']}")
        rendered = mpa.render_markdown(rows)
        actual = DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(actual, rendered, "docs/mine-path-audit.md is out of date; re-run tools/mine_path_audit.py --write")

    def test_doc_has_no_broken_links_or_refs(self) -> None:
        issues = docs_link_audit.audit_docs(doc_files=[DOC_PATH])
        self.assertEqual(issues, [], f"Broken links in docs/mine-path-audit.md: {issues}")

    def test_sabotage_removed_cs_anchor_and_stale_report_detected(self) -> None:
        # 1. Sabotage a synthetic scripts/ copy where WorkMine is removed -> line anchor becomes None
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "scripts").mkdir()
            (tmp_root / "scripts" / "SkirmishMining.cs").write_text("// WorkMine removed\n", encoding="utf-8")
            self.assertIsNone(mpa.find_line_number("scripts/SkirmishMining.cs", r"public bool WorkMine\(", root=tmp_root))

        # 2. Sabotage rendered report line -> mismatch detected
        rows = mpa.build_rows(ROOT)
        rendered = mpa.render_markdown(rows)
        sabotaged = rendered.replace("`адаптер порта`: **2**", "`адаптер порта`: **0**")
        self.assertNotEqual(sabotaged, DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
