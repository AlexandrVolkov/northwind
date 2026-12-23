"""G76 tests: completeness of docs/adapters-undocumented.md against live docs/adapter-registry.md."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import adapters_undocumented_audit as audit  # noqa: E402


class AdaptersUndocumentedTest(unittest.TestCase):
    def test_check_cli_succeeds(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)

    def test_every_undocumented_adapter_is_cataloged(self) -> None:
        items = audit.parse_undocumented()
        self.assertGreaterEqual(len(items), 35)
        missing = [(i["file"], i["symbol"]) for i in items if (i["file"], i["symbol"]) not in audit.CATALOG]
        self.assertEqual(missing, [], f"uncataloged undocumented adapters: {missing}")

    def test_sabotage_detects_uncataloged_entry(self) -> None:
        items = audit.parse_undocumented()
        fake = [*items, {"file": "scripts/Fake.cs", "line": "1", "symbol": "FakeAdapter", "kind": "временный адаптер", "snippet": "fake"}]
        rendered = audit.render_report(fake)
        self.assertIn("НЕ ОПИСАН В КАТАЛОГЕ", rendered)
        self.assertNotEqual(rendered, audit.OUT_DOC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
