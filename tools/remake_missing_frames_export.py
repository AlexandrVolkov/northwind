#!/usr/bin/env python3
"""G174 generator & verifier: exact frame export list for the 7 missing HD kinds.

Reads ``data/remake_frames.csv``, ``assets/imported/battle_frames.json``,
``assets/imported/templates.json``, and ``assets/remake/hd/*.json`` to produce
``data/remake_missing_frames.csv`` (zero raw game bytes, zero images).

Verifies:
  1. ``#1118`` Horde tent damage frames (``ARMY__01.DAT:18`` 2303..2310) are already exported in HD.
  2. Every row in ``data/remake_missing_frames.csv`` is NOT already present in
     ``assets/imported/battle_frames.json`` or ``assets/remake/hd/*.json``.
  3. When ``--game`` / ``NORTHWIND_GAME`` is provided, every row's ``frame_index`` actually
     decodes from the real ``*.SPR`` file with exact ``width * height`` pixels and matching
     ``team_color`` flag (any pixel index >= 240).

Usage:
  python3 tools/remake_missing_frames_export.py --write
  python3 tools/remake_missing_frames_export.py --check
  python3 tools/remake_missing_frames_export.py --check --game /path/to/Program_Executable_Files
"""
from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from import_game import decode_spr_frame  # noqa: E402

CSV_OUT = ROOT / "data" / "remake_missing_frames.csv"

FIELDNAMES = [
    "group_num",
    "group_key",
    "spr_file",
    "template_file",
    "template_index",
    "frame_index",
    "width",
    "height",
    "anchor_x",
    "anchor_y",
    "palette",
    "team_color",
    "motion_or_effect",
    "existing_sheet",
    "existing_sheet_cell",
    "pixel_dup_of_hd",
    "skip_site",
]

# Owner metadata for the 7 remaining playable missing kinds from docs/remake-hd-missing.md
# (after #1118 already exported ARMY__01.DAT:18 Horde tent damage frames 2303..2310).
OWNER_SPECS: dict[str, dict[str, Any]] = {
    "ARMY__01.DAT:15 Рабочий": {
        "group_num": 1,
        "group_key": "horde_workers",
        "template_file": "ARMY__01.DAT",
        "template_index": 15,
        "skip_site": "prepare_skirmish_frames.py:horde_loop (missing 15,16,17); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__01.DAT:16 Рабочий": {
        "group_num": 1,
        "group_key": "horde_workers",
        "template_file": "ARMY__01.DAT",
        "template_index": 16,
        "skip_site": "prepare_skirmish_frames.py:horde_loop (missing 15,16,17); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__01.DAT:17 Рабочий": {
        "group_num": 1,
        "group_key": "horde_workers",
        "template_file": "ARMY__01.DAT",
        "template_index": 17,
        "skip_site": "prepare_skirmish_frames.py:horde_loop (missing 15,16,17); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__05.DAT:0 Птица": {
        "group_num": 2,
        "group_key": "bird_hover",
        "template_file": "ARMY__05.DAT",
        "template_index": 0,
        "skip_site": "prepare_skirmish_frames.py:bird_frames (action_frames omits resting hover tail 180..211); hd_sprites.py:rebuilds ARMY__05_DAT_0 from battle_frames.json",
    },
    "ARMY__03.DAT:8 Ворон": {
        "group_num": 3,
        "group_key": "raven_hover",
        "template_file": "ARMY__03.DAT",
        "template_index": 8,
        "skip_site": "prepare_skirmish_frames.py:raven_frames (action_frames omits resting hover tail 615..646); hd_sprites.py:rebuilds ARMY__03_DAT_8 from battle_frames.json",
    },
    "ARMY__03.DAT:10 Cундук+розов.": {
        "group_num": 4,
        "group_key": "chests_10_11",
        "template_file": "ARMY__03.DAT",
        "template_index": 10,
        "skip_site": "prepare_skirmish_frames.py:scenery_loop (reads only map 1 scenario.json and hardcodes chest 9, omits 10,11); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__03.DAT:11 Сундук+шар": {
        "group_num": 4,
        "group_key": "chests_10_11",
        "template_file": "ARMY__03.DAT",
        "template_index": 11,
        "skip_site": "prepare_skirmish_frames.py:scenery_loop (reads only map 1 scenario.json and hardcodes chest 9, omits 10,11); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__02:EFF 0x09 (обломки катапульты)": {
        "group_num": 5,
        "group_key": "siege_destruction",
        "template_file": "ARMY__02.EFF",
        "template_index": 9,
        "skip_site": "prepare_skirmish_frames.py:army02_eff (missing EFF 0x09); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__02:EFF 0x16 (взрыв/пыль 128x128)": {
        "group_num": 5,
        "group_key": "siege_destruction",
        "template_file": "ARMY__02.EFF",
        "template_index": 22,
        "skip_site": "prepare_skirmish_frames.py:army02_eff (missing EFF 0x16); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__02:EFF 0x17 (искры/дым 32x32)": {
        "group_num": 5,
        "group_key": "siege_destruction",
        "template_file": "ARMY__02.EFF",
        "template_index": 23,
        "skip_site": "prepare_skirmish_frames.py:army02_eff (missing EFF 0x17); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__02:EFF 0x18 (искры/дым 32x32)": {
        "group_num": 5,
        "group_key": "siege_destruction",
        "template_file": "ARMY__02.EFF",
        "template_index": 24,
        "skip_site": "prepare_skirmish_frames.py:army02_eff (missing EFF 0x18); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__02:EFF 0x20 (тело всадника)": {
        "group_num": 6,
        "group_key": "rider_corpses",
        "template_file": "ARMY__02.EFF",
        "template_index": 32,
        "skip_site": "prepare_skirmish_frames.py:army02_eff (exports only infantry corpse EFF 0x01, omits 0x20); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__01:EFF 0x09 (тело всадника Орды)": {
        "group_num": 6,
        "group_key": "rider_corpses",
        "template_file": "ARMY__01.EFF",
        "template_index": 9,
        "skip_site": "prepare_skirmish_frames.py:army01_eff (exports only infantry corpse EFF 0x01, omits 0x09); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__02:EFF 0x26 (эффект рабочего)": {
        "group_num": 7,
        "group_key": "worker_and_gate_dust",
        "template_file": "ARMY__02.EFF",
        "template_index": 38,
        "skip_site": "prepare_skirmish_frames.py:army02_eff (missing EFF 0x26); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__01:EFF 0x1C (эффект рабочего Орды)": {
        "group_num": 7,
        "group_key": "worker_and_gate_dust",
        "template_file": "ARMY__01.EFF",
        "template_index": 28,
        "skip_site": "prepare_skirmish_frames.py:army01_eff (missing EFF 0x1C); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__01:EFF 0x1B (пыль груза Орды)": {
        "group_num": 7,
        "group_key": "worker_and_gate_dust",
        "template_file": "ARMY__01.EFF",
        "template_index": 27,
        "skip_site": "prepare_skirmish_frames.py:army01_eff (missing EFF 0x1B; pixel-identical to ARMY__02.EFF:26); hd_sprites.py:iterates battle_frames.json",
    },
    "ARMY__01:EFF 0x0A (пыль ворот Орды)": {
        "group_num": 7,
        "group_key": "worker_and_gate_dust",
        "template_file": "ARMY__01.EFF",
        "template_index": 10,
        "skip_site": "prepare_skirmish_frames.py:army01_eff (missing EFF 0x0A; pixel-identical to ARMY__02.EFF:7); hd_sprites.py:iterates battle_frames.json",
    },
}


def _describe_motion(
    tfile: str,
    tidx: int,
    frame: int,
    templates: dict[str, Any],
) -> str:
    if tfile.endswith(".EFF"):
        labels = {
            ("ARMY__02.EFF", 9): f"effect_0x09_catapult_debris_f{frame - 1998}",
            ("ARMY__02.EFF", 22): f"effect_0x16_siege_blast_f{frame - 2054}",
            ("ARMY__02.EFF", 23): f"effect_0x17_siege_spark1_f{frame - 2034}",
            ("ARMY__02.EFF", 24): f"effect_0x18_siege_spark2_f{frame - 2044}",
            ("ARMY__02.EFF", 32): f"effect_0x20_rider_corpse_dir{(frame - 2597) // 4}_stage{(frame - 2597) % 4}",
            ("ARMY__01.EFF", 9): f"effect_0x09_horde_rider_corpse_dir{(frame - 1330) // 4}_stage{(frame - 1330) % 4}",
            ("ARMY__02.EFF", 38): f"effect_0x26_worker_dust_var{(frame - 2701) // 8}_f{(frame - 2701) % 8}",
            ("ARMY__01.EFF", 28): f"effect_0x1c_horde_worker_dust_var{(frame - 2123) // 8}_f{(frame - 2123) % 8}",
            ("ARMY__01.EFF", 27): f"effect_0x1b_horde_cargo_dust_color{(frame - 2059) // 8}_f{(frame - 2059) % 8}",
            ("ARMY__01.EFF", 10): "effect_0x0a_horde_gate_dust_f0",
        }
        return labels[(tfile, tidx)]

    raw = bytes.fromhex(templates[tfile]["templates"][tidx]["raw_record_hex"])
    base = struct.unpack_from("<H", raw, 0x48)[0]
    w4a, w4b = raw[0x4A], raw[0x4B]
    d4f = list(raw[0x4F:0x53])
    v78 = raw[0x78]

    if (tfile, tidx) in {("ARMY__03.DAT", 10), ("ARMY__03.DAT", 11)}:
        return f"chest_open_stage{frame - base}"
    if (tfile, tidx) == ("ARMY__01.DAT", 16):
        off = frame - base
        return f"walk_timber_dir{off // w4a}_f{off % w4a}"
    if (tfile, tidx) == ("ARMY__01.DAT", 17):
        off = frame - base
        return f"walk_ore_dir{off // w4a}_f{off % w4a}"
    if (tfile, tidx) == ("ARMY__01.DAT", 15):
        off = frame - base
        if off < 8 * w4a:
            return f"walk_dir{off // w4a}_f{off % w4a}"
        off -= 8 * w4a
        if off < 8 * w4b:
            return f"work_action_dir{off // w4b}_f{off % w4b}"
        off -= 8 * w4b
        # 4 hit-direction sub-blocks
        cur = 0
        for hit_i, count in enumerate(d4f):
            span = 4 * count
            if off < cur + span:
                sub = off - cur
                return f"death_kind{hit_i}_dir{sub // count}_f{sub % count}"
            cur += span
        return f"extra_f{frame - base}"
    if (tfile, tidx) in {("ARMY__05.DAT", 0), ("ARMY__03.DAT", 8)}:
        # Hovering-in-place block (OriginalUnitMotion.Resting): 8 dirs * v78 starting at base + 8*(4A+4B) + 4*4F + 32
        hover_start = base + 8 * (w4a + w4b) + 4 * raw[0x4F] + 32
        off = frame - hover_start
        return f"hover_rest_dir{off // v78}_f{off % v78}"
    return f"frame_{frame - base}"


def _load_hd_info(root: Path) -> tuple[dict[tuple[str, int], str], dict[tuple[str, int], dict[str, Any]], dict[str, str]]:
    """Return (covered_spr_frames, existing_sheets_by_template, sha_to_hd_ref)."""
    hd_dir = root / "assets" / "remake" / "hd"
    covered: dict[tuple[str, int], str] = {}
    sheets: dict[tuple[str, int], dict[str, Any]] = {}
    for jp in sorted(hd_dir.glob("*.json")):
        parts = jp.stem.rsplit("_", 2)
        if len(parts) != 3 or not parts[2].isdigit():
            continue
        tfile = f"{parts[0]}.{parts[1]}"
        tidx = int(parts[2])
        if tfile.startswith("SMITHY"):
            continue
        spr = tfile.replace(".DAT", ".SPR").replace(".EFF", ".SPR")
        data = json.loads(jp.read_text(encoding="utf-8"))
        sheets[(tfile, tidx)] = {"path": f"assets/remake/hd/{jp.name}", "count": len(data.get("frames", {}))}
        for k in data.get("frames", {}):
            covered[(spr, int(k))] = f"{tfile}:{tidx}:{k}"

    # Map pixel_sha256 -> first covered HD reference
    sha_to_hd: dict[str, str] = {}
    with (root / "data" / "remake_frames.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            key = (r["resource"], int(r["frame_index"]))
            if key in covered and r["pixel_sha256"] not in sha_to_hd:
                sha_to_hd[r["pixel_sha256"]] = covered[key]
    return covered, sheets, sha_to_hd


def build_rows(root: Path = ROOT, game_dir: Path | None = None) -> list[dict[str, Any]]:
    covered, sheets, sha_to_hd = _load_hd_info(root)
    templates = json.loads((root / "assets" / "imported" / "templates.json").read_text(encoding="utf-8"))["armies"]
    bf = json.loads((root / "assets" / "imported" / "battle_frames.json").read_text(encoding="utf-8"))
    bf_set = {(f["template_file"].replace(".DAT", ".SPR").replace(".EFF", ".SPR"), int(f["frame"])) for f in bf.get("frames", [])}

    spr_cache: dict[str, bytes] = {}
    game_files = {p.name.upper(): p for p in game_dir.iterdir() if p.is_file()} if game_dir is not None else {}

    rows_out: list[dict[str, Any]] = []
    with (root / "data" / "remake_frames.csv").open(encoding="utf-8") as fh:
        all_rows = list(csv.DictReader(fh))

    sheet_append_idx: dict[tuple[str, int], int] = {k: v["count"] for k, v in sheets.items()}

    selected: list[tuple[int, str, int, int, dict[str, str], dict[str, Any]]] = []
    for r in all_rows:
        spec = OWNER_SPECS.get(r["owner"])
        if spec is None:
            continue
        spr = r["resource"]
        fidx = int(r["frame_index"])
        if (spr, fidx) in covered or (spr, fidx) in bf_set:
            continue
        selected.append((spec["group_num"], spec["template_file"], spec["template_index"], fidx, r, spec))

    selected.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
    for gnum, tfile, tidx, fidx, r, spec in selected:
        sheet_info = sheets.get((tfile, tidx))
        if sheet_info is not None:
            existing_sheet = sheet_info["path"]
            cell_idx = sheet_append_idx[(tfile, tidx)]
            sheet_append_idx[(tfile, tidx)] = cell_idx + 1
            existing_cell = str(cell_idx)
        else:
            existing_sheet = ""
            existing_cell = "new_sheet"

        team_color = "unknown"
        if game_dir is not None:
            spr = r["resource"]
            if spr not in spr_cache:
                spr_cache[spr] = game_files[spr.upper()].read_bytes()
            pixels = decode_spr_frame(spr_cache[spr], fidx)
            team_color = "COLOR_NN.TAB" if any(v >= 240 for v in pixels) else "none"

        rows_out.append(
            {
                "group_num": str(gnum),
                "group_key": spec["group_key"],
                "spr_file": r["resource"],
                "template_file": tfile,
                "template_index": str(tidx),
                "frame_index": str(fidx),
                "width": r["width"],
                "height": r["height"],
                "anchor_x": r["anchor_x"],
                "anchor_y": r["anchor_y"],
                "palette": "COLOR1.PAL+COLOR_02.TAB",
                "team_color": team_color,
                "motion_or_effect": _describe_motion(tfile, tidx, fidx, templates),
                "existing_sheet": existing_sheet,
                "existing_sheet_cell": existing_cell,
                "pixel_dup_of_hd": sha_to_hd.get(r["pixel_sha256"], ""),
                "skip_site": spec["skip_site"],
            }
        )
    return rows_out


def verify_csv(csv_path: Path, root: Path = ROOT, game_dir: Path | None = None) -> list[str]:
    errors: list[str] = []
    if not csv_path.is_file():
        return [f"Missing {csv_path}"]

    covered, _, _ = _load_hd_info(root)
    bf = json.loads((root / "assets" / "imported" / "battle_frames.json").read_text(encoding="utf-8"))
    bf_set = {(f["template_file"].replace(".DAT", ".SPR").replace(".EFF", ".SPR"), int(f["frame"])) for f in bf.get("frames", [])}

    # Verify #1118 tent damage frames 2303..2310 are ALREADY in HD and NOT in missing CSV
    tent_hd = json.loads((root / "assets" / "remake" / "hd" / "ARMY__01_DAT_18.json").read_text(encoding="utf-8"))["frames"]
    for tf in range(2303, 2311):
        if str(tf) not in tent_hd:
            errors.append(f"#1118 regression: ARMY__01.DAT:18 frame {tf} missing from ARMY__01_DAT_18.json")

    with csv_path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != FIELDNAMES:
            errors.append(f"Unexpected CSV header: {reader.fieldnames}")
            return errors
        rows = list(reader)

    if not rows:
        errors.append("CSV has 0 rows")
        return errors

    seen: set[tuple[str, int]] = set()
    spr_cache: dict[str, bytes] = {}
    game_files = {p.name.upper(): p for p in game_dir.iterdir() if p.is_file()} if game_dir is not None else {}

    for idx, r in enumerate(rows, 2):
        spr = r["spr_file"]
        fidx = int(r["frame_index"])
        w, h = int(r["width"]), int(r["height"])
        key = (spr, fidx)
        if key in seen:
            errors.append(f"Line {idx}: duplicate (spr_file, frame_index) = {key}")
        seen.add(key)
        if key in covered:
            errors.append(f"Line {idx}: frame {key} is ALREADY covered in assets/remake/hd/")
        if key in bf_set:
            errors.append(f"Line {idx}: frame {key} is ALREADY exported in battle_frames.json")
        if r["team_color"] not in {"COLOR_NN.TAB", "none"}:
            errors.append(f"Line {idx}: invalid team_color {r['team_color']!r}")
        if r["existing_sheet"] and not (root / r["existing_sheet"]).is_file():
            errors.append(f"Line {idx}: existing_sheet {r['existing_sheet']!r} does not exist")

        if game_dir is not None:
            if spr not in spr_cache:
                fp = game_files.get(spr.upper())
                if fp is None:
                    errors.append(f"Missing original SPR file {spr} in {game_dir}")
                    continue
                spr_cache[spr] = fp.read_bytes()
            try:
                pixels = decode_spr_frame(spr_cache[spr], fidx)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"Line {idx}: failed to decode {spr}#{fidx}: {exc}")
                continue
            if len(pixels) != w * h:
                errors.append(f"Line {idx}: {spr}#{fidx} decoded {len(pixels)} px != {w}*{h}={w*h}")
            has_team = any(v >= 240 for v in pixels)
            expected_team = r["team_color"] == "COLOR_NN.TAB"
            if has_team != expected_team:
                errors.append(f"Line {idx}: {spr}#{fidx} team_color mismatch: spr={has_team}, csv={expected_team}")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G174 missing HD frames export list generator & verifier.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Generate data/remake_missing_frames.csv")
    group.add_argument("--check", action="store_true", help="Verify data/remake_missing_frames.csv")
    parser.add_argument("--game", type=Path, default=None, help="Optional Program_Executable_Files dir for live SPR decode check")
    args = parser.parse_args(argv)

    game = args.game or (Path(os.environ["NORTHWIND_GAME"]) if os.environ.get("NORTHWIND_GAME") else None)
    if game is not None and not (game / "ARMY__01.SPR").is_file():
        game = None

    if args.write:
        if game is None:
            print("ERROR: --write requires --game or NORTHWIND_GAME to measure team_color from real SPR files.", file=sys.stderr)
            return 1
        rows = build_rows(ROOT, game)
        with CSV_OUT.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDNAMES, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        errs = verify_csv(CSV_OUT, ROOT, game)
        if errs:
            for e in errs[:20]:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        print(f"Wrote {CSV_OUT.relative_to(ROOT)} ({len(rows)} frames across 7 kinds, SPR-verified).")
        return 0

    errs = verify_csv(CSV_OUT, ROOT, game)
    if errs:
        for e in errs[:20]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    mode = "SPR-verified" if game else "manifest-only"
    with CSV_OUT.open(encoding="utf-8", newline="") as fh:
        n = sum(1 for _ in csv.DictReader(fh))
    print(f"OK: data/remake_missing_frames.csv ({n} frames, 0 duplicates, 0 already-exported, {mode}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
