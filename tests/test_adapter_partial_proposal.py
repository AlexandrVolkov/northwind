"""G77 tests: adapter partial-annotation proposal freshness, coverage, and sabotage detection."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import adapter_partial_proposal as prop  # noqa: E402


class AdapterPartialProposalTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(prop.main(["--check"]), 0)

    def test_covers_all_live_no_partial_adapters(self) -> None:
        live = prop._parse_no_partial_rows()
        data = json.loads(prop.OUT_JSON.read_text(encoding="utf-8"))
        self.assertEqual(data["total"], len(live))
        self.assertEqual(sum(data["counts"].values()), data["total"])
        for it in data["items"]:
            self.assertIn(it["decision"], ("partial", "оставить ported", "диапазона нет"))

    def test_sabotage_changes_decision_on_user_exception(self) -> None:
        fake_rows = [
            {"file": "scripts/SkirmishFake.cs", "line": "1", "symbol": "Foo", "summary": "adapter", "continuation": "не описан", "kind": "исключение пользователя"},
            {"file": "scripts/SkirmishFake2.cs", "line": "1", "symbol": "Bar", "summary": "adapter 0x98CC", "continuation": "не описан", "kind": "временный адаптер"},
        ]
        res = prop.build_proposal(fake_rows)
        self.assertEqual(res["items"][0]["decision"], "оставить ported")
        self.assertEqual(res["items"][1]["decision"], "partial")


if __name__ == "__main__":
    unittest.main()
