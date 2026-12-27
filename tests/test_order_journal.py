"""Tests for G165 (docs/order-journal.md and tools/order_journal_audit.py).

Invariant tested without fragile hashes or hardcoded op lists:
every ``LogOrder("...")`` op in ``scripts/`` must have a matching ``case "..."``
executor in ``scripts/SkirmishReplay.cs``. Adding a new op *with* an executor
must pass without editing this test.
"""
from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import order_journal_audit as audit


def _parse_markdown_tables(text: str) -> list[list[list[str]]]:
    tables: list[list[list[str]]] = []
    cur: list[list[str]] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if all(set(c) <= {"-", ":"} and c for c in cells):
                continue
            cur.append(cells)
        else:
            if cur:
                tables.append(cur)
                cur = []
    if cur:
        tables.append(cur)
    return tables


def _copy_sources(dst: pathlib.Path) -> pathlib.Path:
    shutil.copytree(REPO / "scripts", dst / "scripts")
    shutil.copytree(REPO / "remake", dst / "remake")
    return dst


class OrderJournalAuditTests(unittest.TestCase):
    def test_every_log_order_has_replay_executor(self) -> None:
        res = audit.run_audit(REPO)
        self.assertGreater(len(res.writers), 0)
        self.assertEqual(
            res.missing_executors,
            (),
            f"LogOrder ops missing SkirmishReplay executor: {res.missing_executors}",
        )

    def test_doc_in_sync_and_clean(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)
        text = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", text)
        tables = _parse_markdown_tables(text)
        self.assertGreaterEqual(len(tables), 1)
        for t_idx, table in enumerate(tables):
            header, data = table[0], table[1:]
            self.assertGreater(len(data), 1)
            for c_idx in range(len(header)):
                vals = {row[c_idx] for row in data}
                self.assertGreater(
                    len(vals),
                    1,
                    f"table {t_idx} column {header[c_idx]!r} is constant ({vals})",
                )

    def test_new_op_with_executor_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            tribute = root / "scripts" / "SkirmishTribute.cs"
            tribute.write_text(
                tribute.read_text(encoding="utf-8").replace(
                    'LogOrder("Tribute", null);',
                    'LogOrder("Tribute", null); LogOrder("TradeShip", null, 1);',
                    1,
                ),
                encoding="utf-8",
            )
            replay = root / "scripts" / "SkirmishReplay.cs"
            replay.write_text(
                replay.read_text(encoding="utf-8").replace(
                    'case "Tribute": CollectTribute(); break;',
                    'case "Tribute": CollectTribute(); break;\n                    case "TradeShip": break;',
                    1,
                ),
                encoding="utf-8",
            )
            res = audit.run_audit(root)
            self.assertIn("TradeShip", res.writers)
            self.assertIn("TradeShip", res.replay_cases)
            self.assertEqual(res.missing_executors, ())

    def test_sabotage_new_op_without_executor_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            tribute = root / "scripts" / "SkirmishTribute.cs"
            tribute.write_text(
                tribute.read_text(encoding="utf-8").replace(
                    'LogOrder("Tribute", null);',
                    'LogOrder("Tribute", null); LogOrder("OrphanOrder", null);',
                    1,
                ),
                encoding="utf-8",
            )
            res = audit.run_audit(root)
            self.assertEqual(res.missing_executors, ("OrphanOrder",))

    def test_sabotage_removed_replay_case_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            replay = root / "scripts" / "SkirmishReplay.cs"
            orig = replay.read_text(encoding="utf-8")
            mutated = orig.replace('case "Bribe": Bribe(e.Ints[0], e.Ints[1]); break;', "", 1)
            self.assertNotEqual(orig, mutated)
            replay.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertIn("Bribe", res.missing_executors)


if __name__ == "__main__":
    unittest.main()
