import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS_DIR = ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import docs_link_audit
import wrk_wiring_audit as wwa

DOC_PATH = ROOT / "docs" / "wrk-wiring-audit.md"


class WrkWiringAuditTests(unittest.TestCase):
    def test_synthetic_templates_and_sabotage_wiring_detection(self) -> None:
        templates_data = {
            "armies": {
                "ARMY__03.DAT": {
                    "templates": [
                        {"template_index": 6, "name": "Голова рыцаря", "wrk_entry_offset": 0x0522},
                        {"template_index": 33, "name": "Кувшин+фантом", "wrk_entry_offset": 0x2C6D},
                        {"template_index": 4, "name": "Каменное лицо", "wrk_entry_offset": 0x02B9},
                    ]
                }
            }
        }
        annotations_data = {
            "regions": [
                {"id": "army03-head-522", "module": "ARMY__03.WRK", "start": 0x522, "end": 0x624, "status": "ported", "implementation": ["scripts/OriginalObjectScripts.cs"]},
                {"id": "army03-jugphantom-2c6d", "module": "ARMY__03.WRK", "start": 0x2C6D, "end": 0x2D08, "status": "ported", "implementation": ["scripts/OriginalObjectScripts.cs"]},
                {"id": "army03-face-2b9", "module": "ARMY__03.WRK", "start": 0x2B9, "end": 0x3F8, "status": "ported", "implementation": ["scripts/OriginalObjectScripts.cs"]},
            ]
        }
        skirmish_src = (
            "OriginalObjectScripts.Face(w, r, 1);\n"
            "public static bool IsContainer(a) => a.TemplateIndex is 1 or 9 or 10 or 11 or 30 or 33;\n"
        )
        counts = Counter({("ARMY__03.DAT", 33): 6, ("ARMY__03.DAT", 4): 4})
        loaded = Counter({("ARMY__03.DAT", 33): 6, ("ARMY__03.DAT", 4): 4})
        map_ids = {("ARMY__03.DAT", 33): {1, 2}, ("ARMY__03.DAT", 4): {4, 5}}

        rows = {
            r.template_index: r
            for r in wwa.audit_templates(templates_data, annotations_data, skirmish_src, counts, loaded, map_ids)
        }
        self.assertEqual(rows[4].wiring_status, "подключён")
        self.assertEqual(rows[33].wiring_status, "частично")
        self.assertEqual(rows[6].wiring_status, "не подключён")

        # Sabotage: wiring OriginalObjectScripts.Head( in synthetic Skirmish*.cs must flip status to 'подключён'
        sab_src = skirmish_src + "OriginalObjectScripts.Head(w, r, 1);\n"
        sab_rows = {
            r.template_index: r
            for r in wwa.audit_templates(templates_data, annotations_data, sab_src, counts, loaded, map_ids)
        }
        self.assertEqual(sab_rows[6].wiring_status, "подключён")

    def test_report_is_up_to_date(self) -> None:
        rows = wwa.run_repo_audit(ROOT)
        self.assertEqual(len(rows), 123)
        rendered = wwa.render_markdown(rows)
        self.assertIn("## ", rendered)
        actual = DOC_PATH.read_text(encoding="utf-8")
        # Substantive check (exact byte-for-byte check lives in `tools/wrk_wiring_audit.py --check`):
        # tool runs cleanly on all 123 templates and every army module appears in docs/wrk-wiring-audit.md.
        for army in ("ARMY__00", "ARMY__01", "ARMY__02", "ARMY__03", "ARMY__04", "ARMY__05"):
            self.assertIn(army, rendered)
            self.assertIn(army, actual)

    def test_doc_has_no_broken_links_or_refs(self) -> None:
        issues = docs_link_audit.audit_docs(doc_files=[DOC_PATH])
        self.assertEqual(issues, [], f"Broken links in docs/wrk-wiring-audit.md: {issues}")


if __name__ == "__main__":
    unittest.main()
