"""Tests for G164 (docs/remake-state.md and tools/remake_state_audit.py)."""
from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import remake_state_audit as audit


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


class RemakeStateAuditTests(unittest.TestCase):
    def test_doc_in_sync_and_clean(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)
        text = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", text)
        tables = _parse_markdown_tables(text)
        self.assertGreaterEqual(len(tables), 3)
        for t_idx, table in enumerate(tables):
            header, data = table[0], table[1:]
            self.assertGreater(len(data), 1, f"table {t_idx} too small")
            for c_idx in range(len(header)):
                vals = {row[c_idx] for row in data}
                self.assertGreater(
                    len(vals),
                    1,
                    f"table {t_idx} column {header[c_idx]!r} is constant ({vals})",
                )

    def test_image_skip_world_independence(self) -> None:
        res = audit.run_audit(REPO)
        self.assertGreater(len(res.image_skip_fields), 0)
        for proof in res.skip_proofs:
            self.assertEqual(
                proof.world_mutations,
                (),
                f"[ImageSkip] field {proof.field} touches world state: {proof.world_mutations}",
            )
            self.assertGreater(len(proof.refs), 0, f"unused [ImageSkip] field {proof.field}")

    def test_named_symbols_present(self) -> None:
        res = audit.run_audit(REPO)
        self.assertIn("<Journal>k__BackingField", res.world_image_skipped)
        self.assertIn("_accumulator", res.world_image_of_replay)
        for prop in ("Rally", "Repeats", "Stocks", "Groups", "Counts", "Alarm", "Lost", "Plans", "Marches", "Chains"):
            self.assertIn(prop, res.remake_state_props)
        self.assertGreaterEqual(len(res.image_default_fields), 50)

    def test_sabotage_image_skip_world_mutation_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            ledger = root / "scripts" / "SkirmishLedger.cs"
            orig = ledger.read_text(encoding="utf-8")
            mutated = orig.replace(
                "_striker = by;",
                "_striker = by; if (_striker != 0) Occupancy.ClearReference(_striker);",
                1,
            )
            self.assertNotEqual(orig, mutated)
            ledger.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            striker = next(p for p in res.skip_proofs if p.field == "_striker")
            self.assertTrue(striker.world_mutations, "Expected world mutation on _striker to be flagged")

    def test_sabotage_new_image_skip_field_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            smithy = root / "scripts" / "SkirmishSmithy.cs"
            orig = smithy.read_text(encoding="utf-8")
            mutated = orig.replace("[ImageDefault] private byte[]? _smithy;", "[ImageSkip] private byte[]? _smithy;", 1)
            self.assertNotEqual(orig, mutated)
            smithy.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            names = {f.name for f in res.image_skip_fields}
            self.assertIn("_smithy", names)
            self.assertNotEqual(audit.render_doc(res), audit.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_removed_remake_state_prop_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            state = root / "remake" / "RemakeState.cs"
            orig = state.read_text(encoding="utf-8")
            mutated = orig.replace("public List<Point> Rally { get; set; } = [];", "", 1)
            self.assertNotEqual(orig, mutated)
            state.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertNotIn("Rally", res.remake_state_props)
            self.assertNotEqual(audit.render_doc(res), audit.DOC_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
