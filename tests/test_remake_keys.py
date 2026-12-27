"""Tests for G167 (docs/remake-keys.md and tools/remake_keys_audit.py).

Includes the duplicate-key invariant test for both ByNames and ByGrid layouts
(plus building-grid conflicts) and 3 real code sabotages without fragile hashes.
"""
from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import remake_keys_audit as audit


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


class RemakeKeysAuditTests(unittest.TestCase):
    def test_no_non_apart_duplicate_keys_and_no_building_grid_clash(self) -> None:
        res = audit.run_audit(REPO)
        self.assertGreater(len(res.acts), 20)
        bad_names = [c for c in res.collisions_by_names if not c.apart_only]
        bad_grid = [c for c in res.collisions_by_grid if not c.apart_only]
        self.assertEqual(bad_names, [], f"Duplicate keys in ByNames: {bad_names}")
        self.assertEqual(bad_grid, [], f"Duplicate keys in ByGrid: {bad_grid}")
        self.assertEqual(
            res.global_vs_building_grid,
            (),
            f"Global keys clash with building Grid letters: {res.global_vs_building_grid}",
        )

    def test_doc_in_sync_and_clean(self) -> None:
        self.assertEqual(audit.main(["--check"]), 0)
        text = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", text)
        tables = _parse_markdown_tables(text)
        self.assertGreaterEqual(len(tables), 2)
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

    def test_sabotage_duplicate_key_in_by_names_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            rs = root / "remake" / "RemakeSettings.cs"
            orig = rs.read_text(encoding="utf-8")
            mutated = orig.replace('new("S", "Стоять", Key.S, 1)', 'new("S", "Стоять", Key.M, 1)', 1)
            self.assertNotEqual(orig, mutated)
            rs.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            bad = [c for c in res.collisions_by_names if not c.apart_only]
            self.assertEqual(len(bad), 1)
            self.assertEqual(bad[0].key, "M")

    def test_sabotage_duplicate_cell_in_by_grid_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            rs = root / "remake" / "RemakeSettings.cs"
            orig = rs.read_text(encoding="utf-8")
            mutated = orig.replace('new("P", "Патруль", Key.P, 3)', 'new("P", "Патруль", Key.P, 2)', 1)
            self.assertNotEqual(orig, mutated)
            rs.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            bad = [c for c in res.collisions_by_grid if not c.apart_only]
            self.assertEqual(len(bad), 1)
            self.assertEqual(bad[0].key, "E")

    def test_sabotage_global_key_clashes_with_building_grid_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_sources(pathlib.Path(td))
            rs = root / "remake" / "RemakeSettings.cs"
            orig = rs.read_text(encoding="utf-8")
            mutated = orig.replace('new("journal", "Журнал", Key.J)', 'new("journal", "Журнал", Key.Q)', 1)
            self.assertNotEqual(orig, mutated)
            rs.write_text(mutated, encoding="utf-8")
            res = audit.run_audit(root)
            self.assertEqual(len(res.global_vs_building_grid), 1)
            self.assertEqual(res.global_vs_building_grid[0][1], "Q")


if __name__ == "__main__":
    unittest.main()
