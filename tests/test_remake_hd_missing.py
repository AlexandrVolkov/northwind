"""G163 tests: verify missing HD frames classification, named symbols, and 3 real sabotages.

Follows Pool 12 rules: NO source_sha256 hashes and NO brittle frozen asset counts that would
break when new HD sheets are added to main.
"""
from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import remake_hd_missing_audit as audit  # noqa: E402


def _stage_copy(tmp: Path) -> None:
    for rel in (
        "data/remake_frames.csv",
        "data/original_producers.json",
        "assets/imported/battle_frames.json",
        "assets/imported/templates.json",
        "assets/imported/scenario.json",
    ):
        dst = tmp / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dst)
    for mp in sorted((ROOT / "assets/imported/maps").glob("*/scenario.json")):
        dst = tmp / mp.relative_to(ROOT)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(mp, dst)
    hd_dst = tmp / "assets/remake/hd"
    hd_dst.mkdir(parents=True, exist_ok=True)
    for jp in (ROOT / "assets/remake/hd").glob("*.json"):
        shutil.copy2(jp, hd_dst / jp.name)


class TestRemakeHdMissing(unittest.TestCase):
    def test_every_missing_frame_is_classified_and_sums_match(self) -> None:
        data = audit.build_audit(ROOT)
        s = data["summary"]
        self.assertEqual(s["unclassified_owners"], [], f"Unclassified missing owners: {s['unclassified_owners']}")
        self.assertEqual(s["unclassified_rows"], 0)
        self.assertEqual(
            s["playable_unique"] + s["nondrawn_unique_non_empty"],
            s["missing_unique_non_empty"],
        )
        self.assertEqual(s["playable_rows"] + s["nondrawn_rows"], s["missing_spr_rows"])
        self.assertTrue(s["all_markers_have_0x80000"], f"Expected 0x80000 flag on all markers: {data['invisible_flags']}")
        self.assertFalse(s["fence25_buildable"], "ARMY__02.DAT:25 should not be in original_producers.json")

    def test_named_symbols_and_doc_cleanliness(self) -> None:
        # Named symbols referenced by docs/remake-hd-missing.md must exist in the codebase
        checks = [
            ("scripts/SkirmishMain.cs", "DrawActor("),
            ("scripts/SkirmishMain.cs", "DrawCircle(point - Vector2.Down * 12, 9, color)"),
            ("remake/HdPictures.cs", "public bool Frame("),
            ("scripts/SkirmishScenery.cs", "UndrawnTemplate("),
            ("scripts/OriginalUnitMotion.cs", "Resting()"),
            ("scripts/OriginalBuildingScripts.cs", "Unit20("),
            ("scripts/OriginalObjectScripts.cs", "public static void Worker("),
        ]
        for rel, needle in checks:
            txt = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(needle, txt, f"Named symbol {needle!r} missing in {rel}")

        # Report cleanliness: no /tmp/ paths and zero constant columns in every table
        doc = audit.DOC_PATH.read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", doc)
        lines = doc.splitlines()
        i = 0
        while i < len(lines):
            if lines[i].startswith("| ") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
                headers = [c.strip() for c in lines[i].strip("|").split("|")]
                rows = []
                j = i + 2
                while j < len(lines) and lines[j].startswith("| "):
                    rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                    j += 1
                if len(rows) >= 2:
                    for col_idx, col_name in enumerate(headers):
                        vals = {r[col_idx] for r in rows}
                        self.assertGreater(
                            len(vals),
                            1,
                            f"Constant column '{col_name}' with value {vals} in table at line {i + 1}",
                        )
                i = j
            else:
                i += 1

    def test_sabotage_1_remove_bird_hd_sheet_increases_missing(self) -> None:
        base = audit.build_audit(ROOT)
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_copy(tmp)
            bird_json = tmp / "assets/remake/hd/ARMY__05_DAT_0.json"
            self.assertTrue(bird_json.is_file())
            bird_json.unlink()
            after = audit.build_audit(tmp)
            self.assertGreater(after["summary"]["missing_spr_rows"], base["summary"]["missing_spr_rows"])
            bird_after = [g for g in after["playable"] if g["key"] == "bird_hover"][0]
            self.assertGreater(bird_after["missing_rows"], 100)

    def test_sabotage_2_removing_tent_damage_frames_reopens_tent_gap(self) -> None:
        base = audit.build_audit(ROOT)
        self.assertFalse(any(g["key"] == "horde_tent_damage" for g in base["playable"]))
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_copy(tmp)
            tent_json = tmp / "assets/remake/hd/ARMY__01_DAT_18.json"
            d = json.loads(tent_json.read_text(encoding="utf-8"))
            for f in range(2303, 2311):
                d["frames"].pop(str(f), None)
            tent_json.write_text(json.dumps(d), encoding="utf-8")
            after = audit.build_audit(tmp)
            self.assertTrue(any(g["key"] == "horde_tent_damage" for g in after["playable"]))

    def test_sabotage_3_unknown_missing_owner_is_caught(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            _stage_copy(tmp)
            csv_p = tmp / "data/remake_frames.csv"
            csv_p.write_text(
                csv_p.read_text(encoding="utf-8")
                + "ARMY__02.SPR,9999,unit,ARMY__02.DAT:99 Неизвестный,walk,N,32,32,16,16,deadbeefcafebabe0000000000000000,true\n",
                encoding="utf-8",
            )
            after = audit.build_audit(tmp)
            self.assertIn("ARMY__02.DAT:99 Неизвестный", after["summary"]["unclassified_owners"])


if __name__ == "__main__":
    unittest.main()
