"""G49 freshness and sabotage tests for tools/adapter_replacement_plan.py."""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import adapter_replacement_plan as g49  # noqa: E402


class AdapterReplacementPlanTests(unittest.TestCase):
    def test_plan_covers_all_adapters_and_pseudo_handlers_g25(self) -> None:
        adapter_rows, pseudo_rows = g49.build_plan_rows(REPO)
        actual = g49.PLAN_PATH.read_text(encoding="utf-8")
        self.assertIn("## Что сделать Claude", actual)
        self.assertGreater(len(adapter_rows), 50)
        self.assertGreaterEqual(len(pseudo_rows), 7)

        # G25 substantive freshness: match (file, symbol) pairs without relying on :LINE
        registered_pairs = set(
            re.findall(r"\|\s*`(scripts/[^`]+\.cs)`\s*\|\s*`([^`]+)`\s*\|", actual)
        )
        for r in adapter_rows:
            self.assertIn(
                (r["file"], r["symbol"]),
                registered_pairs,
                f"Adapter {r['file']} ({r['symbol']}) missing from docs/adapter-replacement-plan.md",
            )

        registered_pseudos = set(
            re.findall(r"\|\s*`(0xf000[0-9a-f]{4})`\s*\|\s*`([A-Za-z_]\w*)`\s*\|", actual)
        )
        for p in pseudo_rows:
            self.assertIn(
                (p["pseudo"], p["name"]),
                registered_pseudos,
                f"Pseudo-handler {p['name']} ({p['pseudo']}) missing from docs/adapter-replacement-plan.md",
            )

    def test_sabotage_new_pseudo_handler_or_dropped_row_detected(self) -> None:
        adapter_rows, pseudo_rows = g49.build_plan_rows(REPO)
        baseline = g49.render_markdown(adapter_rows, pseudo_rows)

        # Sabotage 1: drop one adapter row
        self.assertNotEqual(g49.render_markdown(adapter_rows[:-1], pseudo_rows), baseline)

        # Sabotage 2: add a new fake pseudo-handler
        extra = list(pseudo_rows) + [{
            "pseudo": "0xf000beef",
            "name": "FakeHandler",
            "file": "scripts/SkirmishActionWorld.cs",
            "addr": "unknown",
            "ported": "unclassified",
            "verification": "нет",
            "blocker": "missing",
            "next_step": "classify",
        }]
        self.assertNotEqual(g49.render_markdown(adapter_rows, extra), baseline)


if __name__ == "__main__":
    unittest.main()
