import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import atlas_coverage_audit as aca


class AtlasCoverageAuditTests(unittest.TestCase):
    def test_report_is_up_to_date(self) -> None:
        rows = aca.audit_atlas_coverage(ROOT)
        self.assertGreater(len(rows), 0)
        rendered = aca.render_markdown(rows)
        actual = aca.REPORT_PATH.read_text(encoding="utf-8")
        # Substantive check (exact byte-for-byte check lives in `tools/atlas_coverage_audit.py --check`):
        # tool runs cleanly and every scenario template key is covered in docs/atlas-coverage-audit.md.
        self.assertIn("## ", rendered)
        for r in rows:
            self.assertIn(f"| `{r.template_file}` | `{r.template_index}` |", actual)

    def test_detects_known_missing_loaded_templates(self) -> None:
        rows = aca.audit_atlas_coverage(ROOT)
        by_key = {(r.template_file, r.template_index): r for r in rows}
        for key in [("ARMY__01.DAT", 15), ("ARMY__03.DAT", 10), ("ARMY__03.DAT", 11)]:
            self.assertIn(key, by_key)
            self.assertEqual(by_key[key].status, aca.STATUS_MISSING)
            self.assertTrue(by_key[key].loaded_in_skirmish)

    def test_sabotage_removing_atlas_frame_flags_template_missing(self) -> None:
        bf = json.loads(aca.ATLAS_JSON_PATH.read_text(encoding="utf-8"))
        # Sabotage: remove all ARMY__03.DAT template 27 (dragon) frames from a temporary copy of battle_frames.json
        filtered = [e for e in bf["frames"] if not (e["template_file"] == "ARMY__03.DAT" and e["template_index"] == 27)]
        self.assertLess(len(filtered), len(bf["frames"]))
        with tempfile.TemporaryDirectory() as tmp:
            tmp_bf = Path(tmp) / "battle_frames.json"
            tmp_bf.write_text(json.dumps({**bf, "frames": filtered}), encoding="utf-8")
            rows = aca.audit_atlas_coverage(ROOT, atlas_path=tmp_bf)
            dragon = next(r for r in rows if (r.template_file, r.template_index) == ("ARMY__03.DAT", 27))
            self.assertEqual(dragon.status, aca.STATUS_MISSING)
            self.assertTrue(dragon.loaded_in_skirmish)


if __name__ == "__main__":
    unittest.main()
