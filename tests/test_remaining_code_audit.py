#!/usr/bin/env python3
"""Tests for G32: Remaining LE:1 and *.WRK code registry (G25-compliant non-brittle checks)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import remaining_code_audit as mod  # noqa: E402


class RemainingCodeAuditTests(unittest.TestCase):
    def test_tool_runs_and_report_is_substantively_valid(self) -> None:
        # G25 rule: do NOT assert byte-for-byte match against mutable assembly-coverage.json counts in unittest
        # (exact check lives in `tools/remaining_code_audit.py --check`).
        live_offline = mod.collect(game=None)
        rendered = mod.render_doc(live_offline)
        self.assertIn("## 1. Сводка по модулям", rendered)
        self.assertIn("## Что сделать Claude", rendered)
        self.assertIn("`LE:1`", rendered)

        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertIn("## 1. Сводка по модулям", doc)
        self.assertIn("## Что сделать Claude", doc)
        # Priorities must be monotonically ordered in the collected regions
        prios = [r["priority"] for r in live_offline["regions"]]
        self.assertEqual(prios, sorted(prios))

    def test_fixture_matches_doc_render(self) -> None:
        fixture = json.loads(mod.FIXTURE_PATH.read_text(encoding="utf-8"))
        doc = mod.DOC_PATH.read_text(encoding="utf-8")
        self.assertEqual(doc, mod.render_doc(fixture))

    def test_sabotage_classification_distinguishes_genuine_vs_overlay(self) -> None:
        """Sabotage/unit check: _classify_region must separate genuine remaining code, partial-over-ported, and C75/C76."""
        ann_by_id = {
            "fake-partial": {"id": "fake-partial", "status": "partial", "implementation": []},
            "fake-ported": {"id": "fake-ported", "status": "ported", "implementation": ["scripts/Fake.cs"]},
            "cx-c75-9999": {"id": "cx-c75-9999", "status": "partial", "implementation": []},
        }
        c1, _, _ = mod._classify_region("LE:1", 0x100, 0x200, ["fake-partial"], ann_by_id)
        c2, _, _ = mod._classify_region("LE:1", 0x100, 0x200, ["fake-partial", "fake-ported"], ann_by_id)
        c3, _, _ = mod._classify_region("LE:1", 0x100, 0x106, ["cx-c75-9999", "fake-ported"], ann_by_id)
        self.assertEqual(c1, "genuine_remaining_code")
        self.assertEqual(c2, "partial_over_ported_overlay")
        self.assertEqual(c3, "indirect_call_overlay_c75_c76")


if __name__ == "__main__":
    unittest.main()
