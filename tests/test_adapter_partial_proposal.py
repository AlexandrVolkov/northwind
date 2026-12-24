"""G77 (rework) tests: strict bracket stripping, no blind file-matching, unique justifications <= 3, freshness."""

from __future__ import annotations

import json
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import adapter_partial_proposal as prop  # noqa: E402


class AdapterPartialProposalTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(prop.main(["--check"]), 0)

    def test_bracketed_data_addresses_are_ignored(self) -> None:
        self.assertEqual(prop.extract_code_addresses("shift [1F10] state [1EC6] clock [1CA9]"), [])
        self.assertEqual(prop.extract_code_addresses("calls FS:157 and 0x98CC plus 8227h"), [0x8227, 0x98CC])

    def test_no_justification_repeated_more_than_three_times(self) -> None:
        data = json.loads(prop.OUT_JSON.read_text(encoding="utf-8"))
        live = prop._parse_no_partial_rows()
        self.assertEqual(data["total"], len(live))
        self.assertEqual(sum(data["counts"].values()), data["total"])
        partials = [i for i in data["items"] if i["decision"] == "partial"]
        # Every partial must cite at least one real code address and matched region
        for it in partials:
            self.assertTrue(it["cited_addresses"], f"partial missing address: {it}")
            self.assertTrue(it["matched_regions"], f"partial missing region: {it}")
        reason_counts = Counter(i["reason"] for i in data["items"])
        top_reason, top_count = reason_counts.most_common(1)[0]
        self.assertLessEqual(top_count, 3, f"reason repeated {top_count}x: {top_reason}")
        # Also ensure no identical matched_regions list dominates (> 3 partials)
        region_key_counts = Counter(tuple(i["matched_regions"]) for i in partials)
        if region_key_counts:
            top_regs, top_rc = region_key_counts.most_common(1)[0]
            self.assertLessEqual(top_rc, 3, f"identical regions repeated {top_rc}x: {top_regs}")

    def test_sabotage_data_bracket_never_becomes_partial(self) -> None:
        fake_rows = [
            {"file": "scripts/Skirmish.cs", "line": "1", "symbol": "DataOnly", "summary": "reads [1F10] and [1EC6]", "continuation": "не описан", "kind": "временный адаптер"},
        ]
        res = prop.build_proposal(fake_rows, root=Path("/nonexistent"))
        self.assertEqual(res["items"][0]["decision"], "диапазона нет")


if __name__ == "__main__":
    unittest.main()
