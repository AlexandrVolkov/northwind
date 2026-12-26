#!/usr/bin/env python3
"""Tests for G144: tools/squad_transfer_audit.py, docs/squad-transfer.md, tests/fixtures/squad-transfer.json.

Verifies:
  1. Fixture & doc match (--check, offline and live Unicorn when NORTHWIND_GAME is set).
  2. All tables in docs/squad-transfer.md have zero constant columns and zero /tmp/ paths.
  3. Three real x86 byte-patch sabotages in LE:1 (10442 squad clear, 106F4 metal halving,
     109BE arrived cmd=0x80) visibly alter live Unicorn outputs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import squad_transfer_audit as sta  # noqa: E402


class TestSquadTransferAudit(unittest.TestCase):
    def test_check_offline_and_table_hygiene(self) -> None:
        env = dict(os.environ)
        env.pop("NORTHWIND_GAME", None)
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "squad_transfer_audit.py"), "--check"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

        doc_text = (REPO_ROOT / "docs" / "squad-transfer.md").read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", doc_text)

        fixture = json.loads((REPO_ROOT / "tests" / "fixtures" / "squad-transfer.json").read_text(encoding="utf-8"))
        self.assertGreaterEqual(len(fixture["transitions"]), 12)
        self.assertTrue(all(fixture["port_symbols"].values()))

        # Check zero constant columns in every Markdown table
        tables: list[list[str]] = []
        cur: list[str] = []
        for line in doc_text.splitlines():
            if line.strip().startswith("|") and line.strip().endswith("|"):
                cur.append(line)
            elif cur:
                tables.append(cur)
                cur = []
        if cur:
            tables.append(cur)
        self.assertGreaterEqual(len(tables), 2)
        for ti, tbl in enumerate(tables):
            if len(tbl) < 4:
                continue
            headers = [c.strip() for c in tbl[0].strip().strip("|").split("|")]
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tbl[2:]]
            for ci, h in enumerate(headers):
                vals = {r[ci] for r in rows if ci < len(r)}
                self.assertGreater(len(vals), 1, msg=f"Table #{ti + 1} has constant column {h!r}: {vals}")

    def test_live_unicorn_and_three_x86_sabotages(self) -> None:
        game_env = os.environ.get("NORTHWIND_GAME")
        if not game_env or not (Path(game_env) / "NORWIND.EXE").exists():
            self.skipTest("NORTHWIND_GAME not set")
        game_dir = Path(game_env)

        # 1. Full live --check against stored fixture
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "squad_transfer_audit.py"), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

        ctx = sta._load_game_context(game_dir)

        def run_t01(patches: list[tuple[int, bytes]] | None = None) -> dict:
            return sta._run_transition(
                ctx,
                dict(ctx["original"]),
                case_id="T01_probe",
                label="probe",
                src_map=1,
                dst_map=2,
                player=0,
                direction=2,
                src_revisited=False,
                dst_revisited=False,
                border_pos=(127 * 32 + 16, 40 * 32 + 16),
                direct_arrival_pos=None,
                companions=[{"role": "wounded_militia", "tpl": sta.TPL_MILITIA, "hp": 4, "exp": 7, "squad": 3}],
                hero_spec={"hp": 31, "exp": 12, "squad": 3},
                resources=(1000, 800, 600),
                items=[0x14, 0x05],
                tech_probe_value=0x5A,
                patches=patches,
            )

        base = run_t01()
        self.assertEqual(base["arrived_sample"][0]["squad_1b"], 0)
        self.assertEqual(base["dst_res_after"][0], 1000)
        self.assertEqual(base["arrived_sample"][0]["cmd_14"], 0x80)
        self.assertEqual(base["tech_after_dst"], 0x5A)

        # Sabotage 1: NOP out LE1:0x10442 (mov [esi+0x1b], al -> 88 46 1B)
        s1 = run_t01(patches=[(0x10442, b"\x90\x90\x90")])
        self.assertEqual(s1["arrived_sample"][0]["squad_1b"], 3)
        self.assertNotEqual(s1["arrived_sample"][0]["squad_1b"], base["arrived_sample"][0]["squad_1b"])

        # Sabotage 2: NOP out LE1:0x106F4 (shr dword [ecx+0x18], 1 -> D1 69 18)
        s2 = run_t01(patches=[(0x106F4, b"\x90\x90\x90")])
        self.assertEqual(s2["dst_res_after"][0], 1500)
        self.assertNotEqual(s2["dst_res_after"][0], base["dst_res_after"][0])

        # Sabotage 3: Patch LE1:0x109BE immediate (mov byte [esi+0x14], 0x80 -> 0x00)
        s3 = run_t01(patches=[(0x109BE, b"\xc6\x46\x14\x00")])
        self.assertEqual(s3["arrived_sample"][0]["cmd_14"], 0x00)
        self.assertNotEqual(s3["arrived_sample"][0]["cmd_14"], base["arrived_sample"][0]["cmd_14"])


if __name__ == "__main__":
    unittest.main()
