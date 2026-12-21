#!/usr/bin/env python3
"""Tests for G42 campaign loader master report (tools/campaign_loader_audit.py)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import campaign_loader_audit as mod  # noqa: E402
import docs_link_audit  # noqa: E402


class CampaignLoaderAuditTests(unittest.TestCase):
    def test_report_invariants_and_sync(self) -> None:
        self.assertTrue(mod.DOC_PATH.is_file(), "Missing docs/campaign-loader.md")
        data = mod.collect(ROOT)
        s = data["summary"]
        self.assertEqual(s["g15_items"], 4)
        self.assertEqual(s["g27_items"], 22)
        self.assertEqual(s["g27_non_matching"], 15)
        self.assertEqual(s["g27_partial"], 7)
        self.assertEqual(s["total_items"], 26)
        self.assertGreaterEqual(s["offline_derivable_total"], 18)
        self.assertGreaterEqual(s["runtime_host_count"], 4)

        rendered = mod.render_markdown(data)
        actual = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(actual, rendered)
        self.assertIn("## 2. Единая сводная таблица остатка G15 + G27", actual)
        self.assertIn("## 3. Области, получаемые из данных миссии и образа EXE без запуска игры", actual)
        self.assertIn("## Что сделать Claude", actual)
        self.assertEqual(mod.main(["--check"]), 0)
        self.assertEqual(docs_link_audit.audit_docs(doc_files=[mod.DOC_PATH]), [])

    def test_sabotage_corrupted_doc_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.md"
            bad.write_text("# tampered\n", encoding="utf-8")
            self.assertNotEqual(mod.main(["--doc", str(bad), "--check"]), 0)


if __name__ == "__main__":
    unittest.main()
