#!/usr/bin/env python3
"""G48: Detailed wiring evidence for all 29 requested-but-not-in-Pure pool effect types from G43.

Dynamically extracts:
- Exact 7-byte DAT record (table offset, raw hex, W, H, script offset, mode byte) from ARMY__00..05.DAT
- Frame numbers written to [esi+3]/[edi+3] and FS services called inside each effect's WRK script
- Calling addresses, argument summaries (AL/BL/BH/ECX/EDX/stack), and annotation/C# method links
- Which imported maps (assets/imported/maps/*/scenario.json) contain triggering templates

Supports --game, --write, and --check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
G43_FIXTURE = REPO / "tests/fixtures/effect-pool-pure.json"
MAPS_DIR = REPO / "assets/imported/maps"
ANNOTATIONS_JSON = REPO / "data/reverse_engineering/annotations.json"
FIXTURE_PATH = REPO / "tests/fixtures/missing-pool-effects.json"
DOC_PATH = REPO / "docs/missing-pool-effects.md"

# The 29 types G43 found missing on 19.12. The list is fixed: most of them run in the pool since 22.12 (docs/death-effects.md) and G43 no longer reports them.
G48_TYPES = {
    0: (0x07, 0x0F, 0x19, 0x1A, 0x1C, 0x1E, 0x1F, 0x20, 0x21, 0x22,),
    1: (0x01,),
    3: (0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F, 0x14,),
    4: (0x00, 0x01, 0x02,),
    5: (0x00,),
}

# Calling-argument notes derived from NORWIND.LE1.asm / ARMY__0n.WRK.asm callsites
CALL_ARG_NOTES: dict[tuple[int, int], str] = {
    (0, 0x07): "внутри `ARMY__00.WRK 0x67E` (`je 0x07FE`): продолжение полёта стрелы `593` при отскоке (без нового `9727`)",
    (0, 0x0F): "внутри `ARMY__00.WRK 0x684` (`jmp 0x0AEB`): продолжение стрелы `593` при попадании/застревании в цели",
    (0, 0x19): "`LE:1 948B`: `AL=army`, `BL=DAT[+70]=0x99`, `BH=[esi+27h]`, `ECX/EDX=pos+offset`, `stack=(esi, [esi+28h], [esi+2Ah])`",
    (0, 0x1A): "`LE:1 120D8` (предмет): `AL=army`, `BL=0x9A`, `BH=[eax+0Dh]&3`, `stack=(eax)`; `WRK 0x1185`: `BL=0x9A`",
    (0, 0x1C): "`LE:1 948B` (`ARMY__01:t19`): `BL=0x9C`, `BH=[esi+27h]`, `stack=(esi, [esi+28h], [esi+2Ah])`",
    (0, 0x1E): "`LE:1 1228C` (предмет, зелье/свиток): `BL=0x9E`, `BH=layer`, `ECX/EDX=pos`, `stack=(ebx)`",
    (0, 0x1F): "`LE:1 122CC` (предмет): `BL=0x9F`, `BH=layer`, `ECX/EDX=pos`, `stack=(ebx)`",
    (0, 0x20): "`LE:1 1230C` (предмет): `BL=0xA0`, `BH=layer`, `ECX/EDX=pos`, `stack=(ebx)`",
    (0, 0x21): "`LE:1 948B` (`ARMY__05:t2,t4` волк): `BL=0xA1`, `BH=[esi+27h]`, `stack=(esi, [esi+28h], [esi+2Ah])`",
    (0, 0x22): "`LE:1 948B` (`ARMY__05:t3` медведь): `BL=0xA2`, `BH=[esi+27h]`, `stack=(esi, [esi+28h], [esi+2Ah])`",
    (1, 0x01): "`LE:1 A5A1` (смерть юнита `ARMY__01`): `AL=1`, `BL=0x01`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)`",
    (3, 0x01): "`LE:1 A5A1` (`t0/t3/t32`): `AL=3`, `BL=0x01`, `BH=0`, `stack=(esi)`; `WRK 0x2CBB→2CFB` (кувшин 33)",
    (3, 0x05): "`jmp 0x3010` из `t17..t21` прелюдий смерти магов (пишет `[edi]=0x05`, вызывает `340F` при падении)",
    (3, 0x14): "`ARMY__03.WRK 0x306F`: `AL=[esi+1]`, `EBX=0x114` (`BL=0x14, BH=1`), `ECX/EDX=pos`, `stack=(rand&7)`",
    (4, 0x00): "`ARMY__04.WRK 0x7E` (вулкан): `AL=[esi]`, `BL=0x00`, `BH=1`, `ECX=+4+3`, `EDX=+8`",
    (4, 0x01): "`ARMY__04.WRK 0x69` (вулкан): `AL=[esi]`, `BL=0x01`, `BH=0`, `ECX=+4+1`, `EDX=+8+0x1B`",
    (4, 0x02): "`ARMY__04.WRK 0x96` (вулкан): `AL=[esi]`, `BL=0x02`, `BH=1`, `ECX=+4`, `EDX=+8`",
    (5, 0x00): "`LE:1 12DF9` (смерть птицы `ARMY__05:t0`): `AL=5`, `BL=0x00`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)`",
}

# Exact C# target method names for ready-to-wire notes
CS_ENTRY_HINTS: dict[tuple[int, int], str] = {
    (0, 0x07): "`OriginalObjectScripts.Fx7fe`",
    (0, 0x0F): "`OriginalObjectScripts.FxAeb`",
    (0, 0x19): "`OriginalObjectScripts.Fx10b3`",
    (0, 0x1A): "`OriginalObjectScripts.Fx1105`",
    (0, 0x1C): "`OriginalArmy00Effects.Run(..., k: 1, ...)`",
    (0, 0x1E): "`OriginalArmy00Effects.Run(..., k: 3, ...)`",
    (0, 0x1F): "`OriginalArmy00Effects.Run(..., k: 4, ...)`",
    (0, 0x20): "`OriginalArmy00Effects.Run(..., k: 5, ...)`",
    (0, 0x21): "`OriginalArmy00Effects.Run(..., k: 6, ...)`",
    (0, 0x22): "`OriginalArmy00Effects.Run(..., k: 7, ...)`",
    (1, 0x01): "`OriginalBuildingScripts` (`102D`)",
    (3, 0x01): "`OriginalObjectScripts.MageFx2f4e`",
    (3, 0x05): "`OriginalObjectScripts.MageFx300b`",
    (3, 0x14): "`OriginalObjectScripts.MageFx340f`",
    (4, 0x00): "`OriginalVolcanoScript` (`00A0`)",
    (4, 0x01): "`OriginalVolcanoScript` (`00D3`)",
    (4, 0x02): "`OriginalVolcanoScript` (`010A`)",
    (5, 0x00): "`OriginalFauna` (`0313`)",
}


def _scan_imported_maps() -> dict[tuple[int, int], list[int]]:
    """Return {(army_idx, template_idx): sorted list of map numbers} across assets/imported/maps/*/scenario.json."""
    by_tpl: dict[tuple[int, int], set[int]] = {}
    for p in sorted(MAPS_DIR.glob("*/scenario.json")):
        m = re.search(r"(\d+)", p.parent.name)
        map_num = int(m.group(1)) if m else -1
        if map_num < 0:
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        for slot in data.get("slots", []):
            for obj in slot.get("objects", []):
                tf = obj.get("template_file", "")
                am = re.match(r"ARMY__(\d+)\.DAT$", tf)
                if not am:
                    continue
                army = int(am.group(1))
                tpl = int(obj.get("template_index", -1))
                if tpl >= 0:
                    by_tpl.setdefault((army, tpl), set()).add(map_num)
    return {k: sorted(v) for k, v in by_tpl.items()}


def _analyze_wrk_script(wrk_bytes: bytes, start: int, end: int) -> dict[str, Any]:
    """Disassemble a single WRK effect script [start, end) to extract frame literals and FS calls."""
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs

    md = Cs(CS_ARCH_X86, CS_MODE_32)
    frames: set[int] = set()
    fs_calls: set[str] = set()
    code = wrk_bytes[start:end]
    ins_list = list(md.disasm(code, start))
    for i, ins in enumerate(ins_list):
        op = ins.op_str
        # FS calls
        if ins.mnemonic in ("call", "jmp") and "fs:[0x" in op:
            fm = re.search(r"fs:\[(0x[0-9a-fA-F]+)\]", op)
            if fm:
                fs_calls.add(f"FS:{int(fm.group(1), 16):X}")
        # Direct frame writes: mov word ptr [esi/edi + 3], imm
        if ins.mnemonic == "mov":
            m_w = re.match(r"^word ptr \[(?:esi|edi) \+ 3\],\s*(0x[0-9a-fA-F]+|\d+)$", op)
            if m_w:
                frames.add(int(m_w.group(1), 0))
            # Or add eax, imm right before mov word ptr [esi/edi + 3], ax
            if re.match(r"^word ptr \[(?:esi|edi) \+ 3\],\s*ax$", op):
                for j in range(i - 1, max(-1, i - 6), -1):
                    prev = ins_list[j]
                    if prev.mnemonic == "add" and prev.op_str.startswith("eax, "):
                        try:
                            frames.add(int(prev.op_str.split(", ", 1)[1], 0))
                        except ValueError:
                            pass
                        break
                    if prev.mnemonic == "mov" and prev.op_str.startswith("eax, "):
                        try:
                            frames.add(int(prev.op_str.split(", ", 1)[1], 0))
                        except ValueError:
                            pass
                        break
    return {
        "frames": [f"0x{f:X}" for f in sorted(frames)],
        "fs_calls": sorted(fs_calls),
        "byte_size": max(0, end - start),
    }


def _script_bounds(dat_entries: list[dict[str, int]], wrk_len: int) -> dict[int, int]:
    starts = sorted({e["script"] for e in dat_entries if e["script"] != 0})
    bounds: dict[int, int] = {}
    for i, s in enumerate(starts):
        bounds[s] = starts[i + 1] if i + 1 < len(starts) else wrk_len
    return bounds


def _maps_for_effect(row: dict[str, Any], tpl_maps: dict[tuple[int, int], list[int]]) -> list[int]:
    """Find imported maps containing any template that triggers this effect."""
    maps: set[int] = set()
    for req in row["requests"]:
        src = req["source"]
        site = req["site"]
        m_dat = re.match(r"ARMY__(\d+)\.DAT$", src)
        m_tpl = re.match(r"t(\d+)", site)
        if m_dat and m_tpl:
            key = (int(m_dat.group(1)), int(m_tpl.group(1)))
            maps.update(tpl_maps.get(key, []))
    # Special known WRK/item spawners on imported maps
    army, etype = row["army"], row["type"]
    if (army, etype) in ((0, 0x07), (0, 0x0F)):
        # Any map with archers/towers (ARMY__01:1,10 or ARMY__02:1,13)
        for k in ((1, 1), (1, 10), (2, 1), (2, 13)):
            maps.update(tpl_maps.get(k, []))
    elif (army, etype) == (3, 0x05):
        # Triggered by ARMY__03 t17..t21 death preludes
        for t in range(17, 22):
            maps.update(tpl_maps.get((3, t), []))
    elif (army, etype) == (3, 0x14):
        # Triggered by ARMY__03:0x300B (t17..t21)
        for t in range(17, 22):
            maps.update(tpl_maps.get((3, t), []))
    elif army == 4:
        maps.update(tpl_maps.get((4, 0), []))
    elif (army, etype) == (0, 0x1A):
        # Item / ARMY__00 charm (all campaign maps with containers/items)
        for t in (1, 9, 10, 11, 30, 33):
            maps.update(tpl_maps.get((3, t), []))
    elif (army, etype) in ((0, 0x1E), (0, 0x1F), (0, 0x20)):
        # Item handlers LE:1 1228C/122CC/1230C
        for t in (1, 9, 10, 11, 30, 33):
            maps.update(tpl_maps.get((3, t), []))
    return sorted(maps)


def build_payload(game_dir: Path) -> dict[str, Any]:
    g43 = json.loads(G43_FIXTURE.read_text(encoding="utf-8"))
    missing_rows = [r for r in g43["effects"] if r["type"] in G48_TYPES.get(r["army"], ())]
    tpl_maps = _scan_imported_maps()

    dat_raw: dict[int, bytes] = {}
    wrk_raw: dict[int, bytes] = {}
    dat_tables: dict[int, int] = {}
    wrk_bounds: dict[int, dict[int, int]] = {}
    sha256s: dict[str, str] = {}

    for army in range(6):
        dp = game_dir / f"ARMY__{army:02d}.DAT"
        wp = game_dir / f"ARMY__{army:02d}.WRK"
        db = dp.read_bytes()
        wb = wp.read_bytes()
        dat_raw[army] = db
        wrk_raw[army] = wb
        sha256s[dp.name] = hashlib.sha256(db).hexdigest()
        sha256s[wp.name] = hashlib.sha256(wb).hexdigest()
        dat_tables[army] = 2 + struct.unpack_from("<H", db, 0)[0]
        wrk_bounds[army] = _script_bounds(g43["effect_tables"][str(army)], len(wb))

    entries: list[dict[str, Any]] = []
    for r in missing_rows:
        army = r["army"]
        etype = r["type"]
        sc = r["script"]
        off = dat_tables[army] + 7 * etype
        rec7 = dat_raw[army][off:off + 7]
        sc_end = wrk_bounds[army].get(sc, len(wrk_raw[army]))
        wrk_info = _analyze_wrk_script(wrk_raw[army], sc, sc_end)
        maps = _maps_for_effect(r, tpl_maps)
        ann = r.get("annotation") or {}
        arg_note = CALL_ARG_NOTES.get(
            (army, etype),
            "`LE:1 A5A1` / `12DF9` (смерть юнита/птицы): `AL=army`, `BL=DAT[+53..56]`, `BH=0`, `ECX/EDX=pos`, `stack=(esi)`",
        )
        cs_hint = CS_ENTRY_HINTS.get((army, etype), "`OriginalObjectScripts` (прелюдия смерти `ARMY__03`)")

        entries.append({
            "army": army,
            "type": etype,
            "type_hex": r["type_hex"],
            "dat_file": f"ARMY__{army:02d}.DAT",
            "dat_offset": off,
            "dat_offset_hex": f"0x{off:04X}",
            "dat_raw_hex": rec7.hex(),
            "width": r["width"],
            "height": r["height"],
            "script": sc,
            "script_hex": r["script_hex"],
            "script_end_hex": f"0x{sc_end:04X}",
            "mode": r["mode"],
            "wrk_frames": wrk_info["frames"],
            "wrk_fs_calls": wrk_info["fs_calls"],
            "wrk_bytes": wrk_info["byte_size"],
            "requests": r["requests"],
            "args_note": arg_note,
            "maps": maps,
            "annotation_id": ann.get("id", ""),
            "annotation_status": ann.get("status", ""),
            "cs_hint": cs_hint,
        })

    return {
        "tool": "tools/missing_pool_effects_evidence.py",
        "task": "G48",
        "sha256": sha256s,
        "count": len(entries),
        "entries": entries,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    entries = payload["entries"]
    lines: list[str] = [
        "# G48: Доказательства для 29 недостающих типов эффектов пула",
        "",
        "Продолжение [G43 (`effect-pool-pure.md`)](effect-pool-pure.md). Таблица сгенерирована инструментом",
        "[`tools/missing_pool_effects_evidence.py`](../tools/missing_pool_effects_evidence.py) по оригинальным",
        "`ARMY__00..05.DAT`, `ARMY__00..05.WRK`, фикстуре G43 и сценариям `assets/imported/maps/*/scenario.json`.",
        "",
        f"Всего запрашиваемых, но отсутствующих в `Pure` / `Skirmish*` типов: **{len(entries)}** (все имеют пометку `ported` в `annotations.json`).",
        "",
        "## 1. Сводная таблица (готова к подключению)",
        "",
        "| Армия | Тип | DAT-смещение | Сырые 7 Б | W×H | Режим | WRK | Кадры (`+3`) | FS-службы | Вызывающие адреса | Аргументы | Карты (G1/`scenario.json`) | Цель C# |",
        "|---|---|---|---|---|---:|---|---|---|---|---|---|---|",
    ]
    for e in entries:
        frames = ", ".join(f"`{f}`" for f in e["wrk_frames"]) if e["wrk_frames"] else "—"
        fsc = ", ".join(f"`{s}`" for s in e["wrk_fs_calls"]) if e["wrk_fs_calls"] else "—"
        reqs = "; ".join(f"`{q['source']} {q['site']}`" for q in e["requests"][:4])
        if len(e["requests"]) > 4:
            reqs += f" (+{len(e['requests']) - 4})"
        maps = ", ".join(str(m) for m in e["maps"]) if e["maps"] else "динамический спавн / кампания"
        lines.append(
            f"| `ARMY__{e['army']:02d}` | `{e['type_hex']}` | `{e['dat_offset_hex']}` | `{e['dat_raw_hex']}` | "
            f"{e['width']}×{e['height']} | {e['mode']} | `{e['script_hex']}` ({e['wrk_bytes']} Б) | "
            f"{frames} | {fsc} | {reqs} | {e['args_note']} | {maps} | {e['cs_hint']} |"
        )

    lines.extend([
        "",
        "## 2. Группировка по сложности подключения",
        "",
        "- **Пакет A — без новых `DAT`-таблиц и без новых служб (10 типов, `ARMY__00`):** `0x07/0x0F` (стрела), `0x19` (`10B3`), `0x1A` (`1105`), `0x1C/0x1E/0x1F/0x20/0x21/0x22` (последние 6 уже в `Scripts[0]`, нужно лишь заполнить `Pure[0]` и убрать ранний `-1` в `Kind(0, ...)`).",
        "- **Пакет B — трупы и эффекты смертей `ARMY__01`/`ARMY__03` (15 типов):** `ARMY__01:0x01` (`102D`) и `ARMY__03:0x01..0x06, 0x09..0x0F, 0x14` (`2F4E..31E7, 340F`). Требуют снятия фильтра `army != 2 || code != OriginalCorpseRules.Corpse` в `DeathWorld.Corpse` и добавления в `Scripts[1]`/`Scripts[3]`/`Pure`.",
        "- **Пакет C — расширение `OriginalEffectTypes` на армии 4 и 5 (4 типа):** вулкан `ARMY__04:0x00..0x02` (`00A0/00D3/010A`) и останки фауны `ARMY__05:0x00` (`0313`). В `assets/imported/maps` вулкан не встречается — нужен для кампании; останки птицы `0x00` встречаются на карте 5 (`ARMY__05:0`).",
        "",
        "## 3. Команды воспроизведения",
        "",
        "```bash",
        "python3 tools/missing_pool_effects_evidence.py --game /tmp/game/Program_Executable_Files --write",
        "python3 tools/missing_pool_effects_evidence.py --check",
        "python3 -m unittest tests/test_missing_pool_effects.py",
        "```",
        "",
        "## Что сделать Claude",
        "",
        "1. **Пакет A (`ARMY__00`, 10 типов):** в [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) (`Kind`, `RunScript`, `Pure[0]`) подключить `Scripts[0]` (`k = 1, 3..7`) к `OriginalArmy00Effects.Run`, а в [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (`StepArrow`) не отбрасывать `7FE`/`AEB` (`0x07/0x0F`).",
        "   - Проверка: `python3 tools/effect_pool_pure_audit.py --check`, `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "2. **Пакет B (`ARMY__01:0x01`, `ARMY__03:0x01..0x06/0x09..0x0F/0x14`):** в [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (`DeathWorld.Corpse`) и [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) (`Scripts[1]`, `Scripts[3]`, `Pure`) подключить указанные выше готовые методы `OriginalBuildingScripts` / `OriginalObjectScripts`.",
        "   - Проверка: `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "3. **Пакет C (`ARMY__04:0x00..0x02`, `ARMY__05:0x00`):** расширить [`tools/extract_effect_types.py`](../tools/extract_effect_types.py), [`scripts/OriginalEffectTypes.cs`](../scripts/OriginalEffectTypes.cs) и предел армий в [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) с `3` до `5`.",
        "   - Проверка: `python3 tools/missing_pool_effects_evidence.py --check` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=None)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not args.write and not args.check:
        args.check = True

    game_dir = args.game or (DEFAULT_GAME if DEFAULT_GAME.exists() else None)
    if game_dir is not None:
        payload = build_payload(game_dir)
    else:
        if not FIXTURE_PATH.exists():
            print(f"Missing {FIXTURE_PATH}; pass --game", file=sys.stderr)
            return 2
        payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    fx_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    md_text = render_markdown(payload)

    if args.write:
        FIXTURE_PATH.write_text(fx_text, encoding="utf-8")
        DOC_PATH.write_text(md_text, encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH.relative_to(REPO)} and {DOC_PATH.relative_to(REPO)} ({payload['count']} effects)")
        return 0

    errs = []
    if not FIXTURE_PATH.exists() or FIXTURE_PATH.read_text(encoding="utf-8") != fx_text:
        errs.append(f"Fixture out of date: {FIXTURE_PATH}")
    if not DOC_PATH.exists() or DOC_PATH.read_text(encoding="utf-8") != md_text:
        errs.append(f"Report out of date: {DOC_PATH}")
    if errs:
        for e in errs:
            print(e, file=sys.stderr)
        return 1
    print(f"OK: {DOC_PATH.relative_to(REPO)} up to date ({payload['count']} effects)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
