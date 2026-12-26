#!/usr/bin/env python3
"""Tests for G146: docs/playtest.md and tools/playtest_audit.py.

Verifies:
  1. Live --check passes on docs/playtest.md against repo map/role/diplomacy/episode data.
  2. Player-facing body contains zero hex addresses, segment names, WRK/DAT, or .cs filenames.
  3. Three real data sabotages (coordinate shift in scenario.json, participant rename in
     campaign_roles.json, and message text mutation in original_diplomacy.json) are each
     caught by validate_doc_against_data and CLI --check.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import playtest_audit  # noqa: E402


class TestPlaytestAudit(unittest.TestCase):
    def test_check_passes_on_repo(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "playtest_audit.py"), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")

    def test_body_has_no_hex_or_code_filenames(self) -> None:
        doc_text = (REPO_ROOT / "docs" / "playtest.md").read_text(encoding="utf-8")
        data = playtest_audit.load_repo_data(REPO_ROOT)
        self.assertEqual(playtest_audit.validate_doc_against_data(doc_text, data), [])

        # Inject a hex address into the player body and confirm validator rejects it.
        tampered = doc_text.replace("## Карта 1 — Старт", "## Карта 1 — Старт (0x10802)", 1)
        errs = playtest_audit.validate_doc_against_data(tampered, data)
        self.assertTrue(any("0x10802" in e for e in errs), msg=f"Expected hex error, got: {errs}")

    def _copy_minimal_data_root(self, dst: Path) -> None:
        (dst / "data").mkdir(parents=True, exist_ok=True)
        for fname in ("campaign_roles.json", "original_diplomacy.json", "original_episodes.json"):
            shutil.copy2(REPO_ROOT / "data" / fname, dst / "data" / fname)
        for mid in playtest_audit.MAP_IDS:
            for rel in (playtest_audit.scenario_relpath(mid), playtest_audit.map_relpath(mid)):
                target = dst / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO_ROOT / rel, target)

    def test_real_data_sabotages_caught(self) -> None:
        doc_path = REPO_ROOT / "docs" / "playtest.md"
        doc_text = doc_path.read_text(encoding="utf-8")

        # Sabotage 1: Move Rufin's cell on map 1 in scenario.json (+10 cells X)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._copy_minimal_data_root(root)
            s1_path = root / "assets" / "imported" / "scenario.json"
            sc = json.loads(s1_path.read_text(encoding="utf-8"))
            moved = False
            for obj in sc["slots"][6]["objects"]:
                if obj.get("template_file") == "ARMY__03.DAT" and obj.get("template_index") == 13:
                    obj["raw_x"] = int(obj["raw_x"]) + 320
                    moved = True
            self.assertTrue(moved)
            s1_path.write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")

            data = playtest_audit.load_repo_data(root)
            errs = playtest_audit.validate_doc_against_data(doc_text, data)
            self.assertTrue(any("клетка (108, 107) отсутствует" in e for e in errs), msg=f"errs={errs}")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "playtest_audit.py"),
                    "--check",
                    "--data-root",
                    str(root),
                    "--doc",
                    str(doc_path),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)

        # Sabotage 2: Rename rival 'Илья' on map 1 in campaign_roles.json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._copy_minimal_data_root(root)
            roles_path = root / "data" / "campaign_roles.json"
            roles = json.loads(roles_path.read_text(encoding="utf-8"))
            roles["scenarios"][0]["participants"][3]["name"] = "Самозванец"
            roles_path.write_text(json.dumps(roles, ensure_ascii=False), encoding="utf-8")

            data = playtest_audit.load_repo_data(root)
            errs = playtest_audit.validate_doc_against_data(doc_text, data)
            self.assertTrue(any("Самозванец" in e for e in errs), msg=f"errs={errs}")

        # Sabotage 3: Mutate a diplomacy quote in original_diplomacy.json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._copy_minimal_data_root(root)
            dip_path = root / "data" / "original_diplomacy.json"
            dip = json.loads(dip_path.read_text(encoding="utf-8"))
            changed = False
            for entry in dip["types"]:
                if entry["type"] == 121:
                    entry["text"] = "\x01Подменённый текст сообщения!\xa0"
                    changed = True
            self.assertTrue(changed)
            dip_path.write_text(json.dumps(dip, ensure_ascii=False), encoding="utf-8")

            data = playtest_audit.load_repo_data(root)
            errs = playtest_audit.validate_doc_against_data(doc_text, data)
            self.assertTrue(any("Убирайся с моей территории!" in e for e in errs), msg=f"errs={errs}")


if __name__ == "__main__":
    unittest.main()
