"""Tests for G168 (docs/remake-sounds.md and tools/remake_sounds_audit.py)."""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

import remake_sounds_audit as audit
import sound_source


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


def _copy_repo_slice(dst: pathlib.Path) -> pathlib.Path:
    shutil.copytree(REPO / "scripts", dst / "scripts")
    shutil.copytree(REPO / "remake", dst / "remake")
    (dst / "assets" / "imported" / "sound").mkdir(parents=True)
    shutil.copy2(
        REPO / "assets" / "imported" / "sound" / "manifest.json",
        dst / "assets" / "imported" / "sound" / "manifest.json",
    )
    return dst


class RemakeSoundsAuditTests(unittest.TestCase):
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

    def test_all_candidates_exist_and_match_fx_when_available(self) -> None:
        res = audit.run_audit(REPO)
        self.assertEqual(len(res.catalog), 100)
        for bank, sid in res.referenced_candidates:
            self.assertIn((bank, sid), res.catalog)
        game = os.environ.get("NORTHWIND_GAME")
        if game and pathlib.Path(game, "WORK.FX").exists():
            work = sound_source.decode_bank((pathlib.Path(game) / "WORK.FX").read_bytes())
            self.assertEqual(len(work), 20)
            for slot in work:
                info = res.catalog[("WORK.FX", slot[0].sound)]
                durs = [len(v.pcm) / sound_source.SAMPLE_RATE for v in slot]
                self.assertAlmostEqual(info.min_dur, min(durs), delta=0.005)
                self.assertAlmostEqual(info.max_dur, max(durs), delta=0.005)

    def test_sabotage_missing_candidate_in_manifest_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_repo_slice(pathlib.Path(td))
            mp = root / "assets" / "imported" / "sound" / "manifest.json"
            data = json.loads(mp.read_text(encoding="utf-8"))
            work = next(b for b in data["banks"] if b["source"] == "WORK.FX")
            work["sounds"] = [s for s in work["sounds"] if s["sound"] != 10]
            mp.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                audit.run_audit(root)

    def test_sabotage_duration_change_changes_rendered_doc(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_repo_slice(pathlib.Path(td))
            mp = root / "assets" / "imported" / "sound" / "manifest.json"
            data = json.loads(mp.read_text(encoding="utf-8"))
            work = next(b for b in data["banks"] if b["source"] == "WORK.FX")
            s10 = next(s for s in work["sounds"] if s["sound"] == 10)
            s10["variants"][0]["duration_seconds"] = 9.99
            mp.write_text(json.dumps(data), encoding="utf-8")
            res = audit.run_audit(root)
            self.assertNotEqual(audit.render_doc(res), audit.DOC_PATH.read_text(encoding="utf-8"))

    def test_sabotage_fixing_field_repair_bank_detected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = _copy_repo_slice(pathlib.Path(td))
            skills = root / "scripts" / "SkirmishSkills.cs"
            orig = skills.read_text(encoding="utf-8")
            mutated = orig.replace(
                "Raise(ArmyBank(a.Record[0]), 1, machine.Position);",
                "Raise(\"ARMY__00.FX\", 1, machine.Position);",
                1,
            )
            self.assertNotEqual(orig, mutated)
            skills.write_text(mutated, encoding="utf-8")
            with self.assertRaises(ValueError):
                audit.run_audit(root)


if __name__ == "__main__":
    unittest.main()
