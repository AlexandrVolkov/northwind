#!/usr/bin/env python3
"""G59: Extended player-group selection Unicorn scenarios (continuation of G39).

Reuses the unpatched LE:1 harness from tools/player_group_selection_audit.py to capture
exact [1C87], [1C88], [1C89], [1969], +0x9DF, bitmap +0x7B, and squad/unit bytes across:
  1. building_direct_click: direct click (4965) on player castle (template 2, DAT[+40]&0xC=8)
  2. building_box_select: drag-box (4B12) over castle only (verifies building is skipped)
  3. mixed_box_units_and_buildings: drag-box over 2 militia + 1 archer + castle + barracks
  4. hero_direct_click: direct click (4965) on player leader (template 20, DAT[+40]=0x200F00)
  5. hero_and_units_mixed_box: drag-box over hero (template 20) + 2 militia
  6. deselect_empty_box_and_single_override:
     - 6a: drag-box over empty area while 3-unit group is active (keeps group!)
     - 6b: direct click on empty ground ([0x05]=0, [0x0D]=0x04 unselectable) while group is active
     - 6c: direct click on a single unit while 3-unit group is active (switches [1C89]=0, keeps +9DF)
     - 6d: direct click on a single building while 3-unit group is active ([1C89]=0, [1969]=castle, keeps +9DF)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256  # noqa: E402
from forestry_source import source_constants  # noqa: E402
import player_group_selection_audit as g39  # noqa: E402

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
DEFAULT_FIXTURE = ROOT / "tests/fixtures/player-group-extended.json"
DEFAULT_DOC = ROOT / "docs/player-group-extended.md"


def _compact(snap: dict[str, Any], sinks: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "g1969_rel": snap["g1969_rel"],
        "g1c87_squad_id": snap["g1c87_squad_id"],
        "g1c88_temp_id": snap["g1c88_temp_id"],
        "g1c89_is_group": snap["g1c89_is_group"],
        "g1a1b_panel_dirty": snap["g1a1b_panel_dirty"],
        "g004c_banner_count": snap["g004c_banner_count"],
        "ai_9df_squad_count": snap["ai_9df_squad_count"],
        "ai_7b_allocated_ids": snap["ai_7b_allocated_ids"],
        "squad_member_count_22": snap["squads"][0]["member_count_22"] if snap["squads"] else 0,
        "squad_role_counts_26_36": snap["squads"][0]["role_counts_26_36"] if snap["squads"] else [],
        "squad_raw_sha256_prefix": hashlib.sha256(bytes.fromhex(snap["squads"][0]["raw_hex"])).hexdigest()[:16] if snap["squads"] else "",
        "units_squad_1b": [u["squad_1b"] for u in snap["units"]],
        "units_templates": [u["template"] for u in snap["units"]],
        "sinks_called": [s["name"] for s in sinks],
    }


def _seed_active_group(game: Path, le3_reloc: bytes, dat2: bytes, rng: bytes) -> tuple[Any, list[dict[str, Any]], list[dict[str, Any]]]:
    units = [
        {"cx": 4, "cy": 4, "template": 0, "workflags": 0x0F},  # militia #0 (rel 64)
        {"cx": 5, "cy": 4, "template": 0, "workflags": 0x0F},  # militia #1 (rel 128)
        {"cx": 5, "cy": 5, "template": 1, "workflags": 0x0F},  # archer  #2 (rel 192)
        {"cx": 8, "cy": 8, "template": 2, "workflags": 0x1F},  # castle  #3 (rel 256, outside box)
    ]
    cpu, log = g39._setup_world(game, le3_reloc, dat2, rng, units)
    cpu.mem_write(0x04, bytes([0x00]))
    cpu.mem_write(0x1C7E, struct.pack("<II", 3 * 32, 3 * 32))
    cpu.mem_write(0x1955, struct.pack("<II", 6 * 32, 6 * 32))
    g39._call(cpu, 0x4B12)
    return cpu, log, units


def build_report(game: Path, force_include_buildings_patch: bool = False) -> dict[str, Any]:
    exe_raw = (game / "NORWIND.EXE").read_bytes()
    exe_sha = hashlib.sha256(exe_raw).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE sha256: {exe_sha}")
    le3_reloc = g39._load_relocated_le3(exe_raw)
    dat2_raw = bytearray((game / "ARMY__02.DAT").read_bytes())
    if force_include_buildings_patch:
        # Sabotage: clear DAT[+40] building bits (0x0C) on castle (template 2) and barracks (template 3)
        for t in (2, 3):
            off = 2 + t * 171 + 0x40
            val = struct.unpack_from("<I", dat2_raw, off)[0] & ~0x0C
            struct.pack_into("<I", dat2_raw, off, val)
    dat2 = bytes(dat2_raw)
    rng = bytes(source_constants(game)["random_values"])

    scenarios: dict[str, dict[str, Any]] = {}

    # 1. Direct click on player castle (template 2)
    u1 = [{"cx": 6, "cy": 5, "template": 2, "workflags": 0x1F}]
    cpu, log = g39._setup_world(game, le3_reloc, dat2, rng, u1)
    cpu.mem_write(0x00, struct.pack("<H", 0))
    cpu.mem_write(0x04, bytes([0x08]))
    cpu.mem_write(0x05, struct.pack("<I", g39.POOL_ADDR + 64))
    cpu.mem_write(0x0D, bytes([0x01]))
    g39._call(cpu, 0x4965)
    scenarios["building_direct_click"] = _compact(g39._snapshot_state(cpu, len(u1)), log)

    # 2. Drag-box around castle only (must skip building and keep +9DF=0)
    cpu, log = g39._setup_world(game, le3_reloc, dat2, rng, u1)
    cpu.mem_write(0x04, bytes([0x00]))
    cpu.mem_write(0x1C7E, struct.pack("<II", 5 * 32, 4 * 32))
    cpu.mem_write(0x1955, struct.pack("<II", 8 * 32, 7 * 32))
    g39._call(cpu, 0x4B12)
    scenarios["building_box_select"] = _compact(g39._snapshot_state(cpu, len(u1)), log)

    # 3. Mixed drag-box: 2 militia + 1 archer + castle + barracks
    u3 = [
        {"cx": 4, "cy": 4, "template": 0, "workflags": 0x0F},
        {"cx": 5, "cy": 4, "template": 0, "workflags": 0x0F},
        {"cx": 5, "cy": 5, "template": 1, "workflags": 0x0F},
        {"cx": 6, "cy": 5, "template": 2, "workflags": 0x1F},  # castle
        {"cx": 4, "cy": 6, "template": 3, "workflags": 0x1F},  # barracks
    ]
    cpu, log = g39._setup_world(game, le3_reloc, dat2, rng, u3)
    cpu.mem_write(0x04, bytes([0x00]))
    cpu.mem_write(0x1C7E, struct.pack("<II", 3 * 32, 3 * 32))
    cpu.mem_write(0x1955, struct.pack("<II", 8 * 32, 8 * 32))
    g39._call(cpu, 0x4B12)
    scenarios["mixed_box_units_and_buildings"] = _compact(g39._snapshot_state(cpu, len(u3)), log)

    # 4. Hero (leader, template 20) direct click
    u4 = [{"cx": 4, "cy": 4, "template": 20, "workflags": 0x0F}]
    cpu, log = g39._setup_world(game, le3_reloc, dat2, rng, u4)
    cpu.mem_write(0x00, struct.pack("<H", 0))
    cpu.mem_write(0x04, bytes([0x08]))
    cpu.mem_write(0x05, struct.pack("<I", g39.POOL_ADDR + 64))
    cpu.mem_write(0x0D, bytes([0x01]))
    g39._call(cpu, 0x4965)
    scenarios["hero_direct_click"] = _compact(g39._snapshot_state(cpu, len(u4)), log)

    # 5. Mixed drag-box: hero (template 20) + 2 militia
    u5 = [
        {"cx": 4, "cy": 4, "template": 20, "workflags": 0x0F},  # leader/hero
        {"cx": 5, "cy": 4, "template": 0, "workflags": 0x0F},   # militia
        {"cx": 5, "cy": 5, "template": 0, "workflags": 0x0F},   # militia
    ]
    cpu, log = g39._setup_world(game, le3_reloc, dat2, rng, u5)
    cpu.mem_write(0x04, bytes([0x00]))
    cpu.mem_write(0x1C7E, struct.pack("<II", 3 * 32, 3 * 32))
    cpu.mem_write(0x1955, struct.pack("<II", 7 * 32, 7 * 32))
    g39._call(cpu, 0x4B12)
    scenarios["hero_and_units_mixed_box"] = _compact(g39._snapshot_state(cpu, len(u5)), log)

    # 6a. Drag-box over empty area while 3-unit group is active
    cpu, log, u6 = _seed_active_group(game, le3_reloc, dat2, rng)
    log.clear()
    cpu.mem_write(0x04, bytes([0x00]))
    cpu.mem_write(0x1C7E, struct.pack("<II", 20 * 32, 20 * 32))
    cpu.mem_write(0x1955, struct.pack("<II", 25 * 32, 25 * 32))
    g39._call(cpu, 0x4B12)
    scenarios["deselect_empty_box_keeps_group"] = _compact(g39._snapshot_state(cpu, len(u6)), log)

    # 6b. Direct click on empty/unselectable ground ([0x05]=0, [0x0D]=0x04) while group is active
    cpu, log, u6 = _seed_active_group(game, le3_reloc, dat2, rng)
    log.clear()
    cpu.mem_write(0x00, struct.pack("<H", 0))
    cpu.mem_write(0x04, bytes([0x08]))
    cpu.mem_write(0x05, struct.pack("<I", 0))
    cpu.mem_write(0x0D, bytes([0x04]))  # bit 2 set -> not selectable
    g39._call(cpu, 0x4965)
    scenarios["deselect_empty_click_keeps_group"] = _compact(g39._snapshot_state(cpu, len(u6)), log)

    # 6c. Direct click on single unit while 3-unit group is active
    cpu, log, u6 = _seed_active_group(game, le3_reloc, dat2, rng)
    log.clear()
    cpu.mem_write(0x00, struct.pack("<H", 0))
    cpu.mem_write(0x04, bytes([0x08]))
    cpu.mem_write(0x05, struct.pack("<I", g39.POOL_ADDR + 64))  # militia #0
    cpu.mem_write(0x0D, bytes([0x01]))
    g39._call(cpu, 0x4965)
    scenarios["deselect_group_by_single_unit_click"] = _compact(g39._snapshot_state(cpu, len(u6)), log)

    # 6d. Direct click on castle while 3-unit group is active
    cpu, log, u6 = _seed_active_group(game, le3_reloc, dat2, rng)
    log.clear()
    cpu.mem_write(0x00, struct.pack("<H", 0))
    cpu.mem_write(0x04, bytes([0x08]))
    cpu.mem_write(0x05, struct.pack("<I", g39.POOL_ADDR + 256))  # castle #3
    cpu.mem_write(0x0D, bytes([0x01]))
    g39._call(cpu, 0x4965)
    scenarios["deselect_group_by_building_click"] = _compact(g39._snapshot_state(cpu, len(u6)), log)

    return {
        "format_version": 1,
        "task": "G59",
        "exe_sha256": exe_sha,
        "scenarios": scenarios,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# G59. Группа игрока: здания, смешанное выделение, герой и снятие выделения",
        "",
        "Продолжение [G39](player-group-selection.md). Генератор: [player_group_extended_audit.py](../tools/player_group_extended_audit.py), "
        "фикстура: [player-group-extended.json](../tests/fixtures/player-group-extended.json), "
        "тест: [test_player_group_extended.py](../tests/test_player_group_extended.py).",
        "",
        "Все 9 сценариев выполнены на непатченном `LE:1` (`0x4965`, `0x4B12`, `0x200B5`, `0xB616`, `0x6A73`, `0x6ACD`, `0x205FB`, `0x1F3E9`) в Unicorn.",
        "",
        "## Итог по сценариям",
        "",
        "| Сценарий | `[1969]` (rel) | `[1C87]` | `[1C89]` | `+9DF` | Членов (`+22`) | `unit[+1B]` | `ai[+7B]` |",
        "|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for name, s in report["scenarios"].items():
        lines.append(
            f"| `{name}` | `{s['g1969_rel']}` | `{s['g1c87_squad_id']}` | `{s['g1c89_is_group']}` | "
            f"`{s['ai_9df_squad_count']}` | {s['squad_member_count_22']} | `{s['units_squad_1b']}` | `{s['ai_7b_allocated_ids']}` |"
        )
    lines.extend([
        "",
        "## Ключевые наблюдения",
        "",
        "1. **Здание (`template 2`, `DAT[+40]&0xC=8`):** прямой щелчок выбирает замок в `[1969]` (`[1C89]=0`, `+9DF=0`); рамка только по зданию пропускает его и оставляет `+9DF=0`.",
        "2. **Смешанная рамка (2 ополченца + лучник + замок + казарма):** оба здания пропущены (`+1B=0`), в группу `0xFF` попадают ровно **3** юнита.",
        "3. **Герой/предводитель (`template 20`, `DAT[+40]=0x200F00`, `&0xC=0`):** в отличие от зданий, предводитель **проходит** фильтр `B616` и входит в группу `0xFF` наравне с двумя ополченцами (`member_count=3`).",
        "4. **Снятие выделения / пустые клики:** пустая рамка (`EAX=0`) и щелчок по невыбираемой клетке (`[0x0D]&4!=0`) **сохраняют** активную группу (`[1C89]=1`, `[1C87]=0xFF`, `+9DF=1`). Переключение на одиночный юнит или здание ставит `[1C89]=0`, `[1969]=obj`, но **оставляет** саму запись отряда `+9DF=1` и прежний `[1C87]=0xFF` (чтобы работал клик по флажку группы).",
        "",
        "## Что сделать Claude",
        "",
        "- **Файл:** `scripts/SkirmishMain.cs` (`IssueOrder` / выделение рамкой и щелчком) и `scripts/Skirmish.cs`.",
        "- **Точное изменение:** при переносе выделения в `OriginalAiSquads`: (1) фильтровать рамку по `DAT[+40] & 0xC == 0` (пропускать здания, но **включать** предводителя `template 20`); (2) не сбрасывать активную группу на пустой рамке или клике по пустой клетке; (3) при клике на одиночный юнит/здание переключать `[1C89]=0`, `[1969]=obj`, сохраняя `+9DF` и `[1C87]`.",
        "- **Чем проверить:** `NORTHWIND_GAME=\"$GAME\" python3 tools/player_group_extended_audit.py --game \"$GAME\" --check` и `NORTHWIND_GAME=\"$GAME\" python3 -m unittest tests/test_player_group_extended.py`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extended player-group selection Unicorn scenarios (G59).")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    report = build_report(args.game)
    ftext = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    dtext = render_markdown(report)
    if args.write:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(ftext, encoding="utf-8")
        args.doc.write_text(dtext, encoding="utf-8")
        print(f"Wrote {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} ({len(report['scenarios'])} scenarios)")
        return 0
    if args.check:
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != ftext:
            raise SystemExit(f"Fixture out of date: {args.fixture}")
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != dtext:
            raise SystemExit(f"Document out of date: {args.doc}")
        print(f"OK: G59 verified ({len(report['scenarios'])} scenarios)")
        return 0
    print(ftext, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
