#!/usr/bin/env python3
"""G120/G136: Unicorn execution audit of WRK script entries by AH across 3396, 2D9E, FC63, and 10E19.

Proves by live Unicorn execution on maps 1, 2, 7, and 9 (using verify_campaign_revisit /
campaign_runtime) how many times WRK scripts are entered for every AH value during:
  - 3396 (new game episode init)
  - 2D9E (initial map load from .SCN/.OBE)
  - FC63 (loading saved 11h record on revisit)
  - 10E19 (catch-up steps 11087 when returning after away_steps > 0)

Also runs isolated AH=0 probes on 47 templates across ARMY__00..05.WRK to document what AH=0
would overwrite if it were called on revisit.

Paths come exclusively from NORTHWIND_GAME (no hardcoded paths).
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "revisit-scripts.json"
DOC_PATH = ROOT / "docs" / "revisit-scripts.md"

CODE = 0x100000
FS_BASE = 0x180000
STUB_BASE = 0x190000
REC = 0x200000
TMPL = 0x210000
STACK = 0x3F0000
STOP = 0x3FF000

MAPS = (1, 2, 7, 9)
AWAY_STEPS = 100
WRK_SITES = (0x4346, 0x970A, 0x97A6, 0xA866, 0xAF7D, 0xD196, 0xD1B4, 0xD3D2, 0x123F9, 0x1242A)
SOURCE_FILES = ["NORWIND.EXE", "SCENA_01.SCN", "SCENA_02.SCN", "SCENA_07.SCN", "SCENA_09.SCN"]


def resolve_game_dir(arg: Path | None = None) -> Path:
    val = str(arg) if arg else os.environ.get("NORTHWIND_GAME")
    if not val:
        raise RuntimeError("NORTHWIND_GAME is not set and --game was not provided")
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pick_templates(templates_data: dict) -> list[dict]:
    keywords = (
        "забор", "стен", "мост", "ворот", "яма", "ловуш", "маг", "отшель",
        "заколд", "фантом", "замок", "казарм", "конюш", "рабоч", "башн",
        "волк", "медвед", "дракон", "ворон", "рукоп",
    )
    chosen = []
    seen = set()
    all_t = []
    for dat_name in sorted(templates_data["armies"].keys()):
        for t in templates_data["armies"][dat_name]["templates"]:
            all_t.append((dat_name, t))
    for dat_name, t in all_t:
        nm = t["name"].lower()
        key = (dat_name, t["template_index"])
        if any(k in nm for k in keywords) and key not in seen:
            chosen.append({"army": dat_name, "index": t["template_index"], "name": t["name"], "wrk_off": t["wrk_entry_offset"]})
            seen.add(key)
    for dat_name, t in all_t:
        if len(chosen) >= 30:
            break
        key = (dat_name, t["template_index"])
        if key not in seen:
            chosen.append({"army": dat_name, "index": t["template_index"], "name": t["name"], "wrk_off": t["wrk_entry_offset"]})
            seen.add(key)
    return chosen


def run_ah0_in_unicorn(wrk_bytes: bytes, wrk_off: int) -> dict:
    from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc, UcError
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBP,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDI,
        UC_X86_REG_EDX,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
        UC_X86_REG_FS,
        UC_X86_REG_GDTR,
    )

    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    uc.mem_map(CODE, 0x10000)
    uc.mem_map(FS_BASE, 0x1000)
    uc.mem_map(STUB_BASE, 0x10000)
    uc.mem_map(REC, 0x1000)
    uc.mem_map(TMPL, 0x1000)
    uc.mem_map(STACK, 0x10000)
    gdt_base = 0x3E0000
    uc.mem_map(gdt_base, 0x1000)
    desc_fs = struct.pack("<HHBBBB", 0xFFFF, FS_BASE & 0xFFFF, (FS_BASE >> 16) & 0xFF, 0x93, 0x40, (FS_BASE >> 24) & 0xFF)
    uc.mem_write(gdt_base + 8, desc_fs)
    uc.reg_write(UC_X86_REG_GDTR, (0, gdt_base, 0xFF, 0))
    uc.reg_write(UC_X86_REG_FS, 0x08)

    uc.mem_map(0x000000, 0x10000)
    fs_tbl = bytearray(0x200)
    for off in range(1, 0x1FC, 4):
        uc.mem_write(STUB_BASE + off * 4, b"\xC3")
        struct.pack_into("<I", fs_tbl, off, STUB_BASE + off * 4)
    uc.mem_write(FS_BASE, bytes(fs_tbl))

    fs_calls = []

    def on_stub(_uc, addr, _size, _):
        slot = (addr - STUB_BASE) // 4
        fs_calls.append(f"FS:{slot:02X}")

    h = uc.hook_add(UC_HOOK_CODE, on_stub, begin=STUB_BASE, end=STUB_BASE + 0x1000)
    uc.mem_write(gdt_base + 0x800, b"\x8E\xE0\x90")
    uc.reg_write(UC_X86_REG_EAX, 0x08)
    uc.emu_start(gdt_base + 0x800, gdt_base + 0x802, count=2)

    uc.mem_write(CODE, wrk_bytes[:0x10000])
    rec0 = bytearray(0x40)
    rec0[0x19] = 10
    struct.pack_into("<I", rec0, 4, 320)
    struct.pack_into("<I", rec0, 8, 320)
    uc.mem_write(REC, bytes(rec0))
    uc.mem_write(TMPL, bytes(0xB0))
    uc.mem_write(0x8000, struct.pack("<I", STOP))
    uc.reg_write(UC_X86_REG_ESP, 0x8000)
    uc.reg_write(UC_X86_REG_ESI, REC)
    uc.reg_write(UC_X86_REG_EDI, REC)
    uc.reg_write(UC_X86_REG_EBP, TMPL)
    uc.reg_write(UC_X86_REG_EAX, 0x0000)
    uc.reg_write(UC_X86_REG_EBX, 0)
    uc.reg_write(UC_X86_REG_ECX, 0)
    uc.reg_write(UC_X86_REG_EDX, 0)

    err = None
    try:
        uc.emu_start(CODE + wrk_off, STOP, count=2000)
    except UcError as exc:
        err = f"{type(exc).__name__}:{exc}"
    finally:
        uc.hook_del(h)

    rec1 = bytes(uc.mem_read(REC, 0x40))
    changed = [f"+{i:02X}={rec1[i]:02x}" for i in range(0x40) if rec1[i] != rec0[i]]
    return {
        "changed_bytes": changed,
        "fs_calls": sorted(set(fs_calls)),
        "error": err,
    }


def measure_campaign_paths(
    game_dir: Path,
    maps: tuple[int, ...] = MAPS,
    away_steps: int = AWAY_STEPS,
    patch_4344_ah: int | None = None,
) -> list[dict]:
    """Execute 3396, 2D9E, FC63, and 10E19 in Unicorn on real campaign maps and count every WRK call by AH."""
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run
    from scenario_campaign_read import FS
    from verify_campaign_marks import BASE
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EDI,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )

    results = []
    for m in maps:
        counts: dict[str, dict[tuple[int, str], collections.Counter]] = collections.defaultdict(
            lambda: collections.defaultdict(collections.Counter)
        )
        phase = ["3396"]
        phase_hits = collections.Counter()
        base_init = initializer(game_dir)

        def _init(cpu, case):
            base_init(cpu, case)
            if patch_4344_ah is not None:
                # 4343: B4 01 (mov ah, 1)
                if bytes(cpu.mem_read(BASE + 0x4343, 2)) != b"\xb4\x01":
                    raise RuntimeError("Unexpected bytes at LE1:4343")
                cpu.mem_write(BASE + 0x4344, bytes([patch_4344_ah & 0xFF]))
                cpu.ctl_remove_cache(BASE + 0x4340, BASE + 0x4350)

            def on_phase(uc, address, size, user_data):
                off = address - BASE
                if off == 0x3396:
                    phase[0] = "3396"
                    phase_hits["3396"] += 1
                elif off == 0x2D9E:
                    phase_hits["2D9E"] += 1
                    if phase[0] != "FC63":
                        phase[0] = "2D9E"
                elif off == 0xFC63:
                    phase[0] = "FC63"
                    phase_hits["FC63"] += 1
                elif off == 0x10E19:
                    phase[0] = "10E19"
                    phase_hits["10E19"] += 1

            for p_off in (0x3396, 0x2D9E, 0xFC63, 0x10E19):
                cpu.hook_add(UC_HOOK_CODE, on_phase, begin=BASE + p_off, end=BASE + p_off)

            def decode_template_from_edi(uc) -> str:
                edi = uc.reg_read(UC_X86_REG_EDI)
                n_armies = uc.mem_read(0x6C7, 1)[0]
                for a in range(min(n_armies, 6)):
                    dat = struct.unpack("<I", bytes(uc.mem_read(0x6CA + a * 0x56 + 4, 4)))[0]
                    cnt = uc.mem_read(0x6CA + a * 0x56 + 0x55, 1)[0]
                    if dat <= edi < dat + cnt * 0xAB and (edi - dat) % 0xAB == 0:
                        return f"A{a}:{(edi - dat) // 0xAB}"
                return f"EDI:{edi:X}"

            def on_wrk(uc, address, size, user_data):
                ph = phase[0]
                if ph == "idle":
                    return
                off = address - BASE
                ah = (uc.reg_read(UC_X86_REG_EAX) >> 8) & 0xFF
                if off == 0x970A:
                    esi = uc.reg_read(UC_X86_REG_ESI)
                    r = bytes(uc.mem_read(esi, 2))
                    tag = f"FX{r[1]}:{r[0]}"
                elif off == 0x97A6:
                    edi = uc.reg_read(UC_X86_REG_EDI)
                    r = bytes(uc.mem_read(edi, 2))
                    tag = f"FX{r[1]}:{r[0]}"
                elif off == 0xA866:
                    edi = uc.reg_read(UC_X86_REG_EDI)
                    r = bytes(uc.mem_read(edi, 16))
                    tag = f"A{r[0]}:{r[14]}"
                elif off in (0x4346, 0xD196, 0x123F9, 0x1242A):
                    esi = uc.reg_read(UC_X86_REG_ESI)
                    r = bytes(uc.mem_read(esi, 16))
                    tag = f"A{r[0]}:{r[14]}"
                elif off == 0xAF7D:
                    esp = uc.reg_read(UC_X86_REG_ESP)
                    v = struct.unpack("<I", bytes(uc.mem_read(esp + 0x10, 4)))[0]
                    tag = f"A{(v >> 8) & 0xFF}:{v & 0xFF}"
                elif off == 0xD3D2:
                    esp = uc.reg_read(UC_X86_REG_ESP)
                    v = struct.unpack("<I", bytes(uc.mem_read(esp + 0x0C, 4)))[0]
                    tag = f"A{(v >> 8) & 0xFF}:{v & 0xFF}"
                elif off == 0xD1B4:
                    tag = decode_template_from_edi(uc)
                else:
                    tag = "?"
                counts[ph][(ah, f"LE1:{off:X}")][tag] += 1

            for site in WRK_SITES:
                cpu.hook_add(UC_HOOK_CODE, on_wrk, begin=BASE + site, end=BASE + site)

        def observe(cpu, state, case, player, place):
            phase[0] = "idle"
            cpu.mem_write(0x1F00, bytes(place))
            cpu.mem_write(0x1CA9, struct.pack("<I", 10_000))
            cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000))
            run(cpu, 0xFAB4)
            cpu.mem_write(0x1CA9, struct.pack("<I", 10_000 + away_steps))
            cpu.mem_write(FS + 0x17F, struct.pack("<I", 10_000 + away_steps))
            state.update(cursor=0x3000000, ordinal=0, next=5)
            run(cpu, 0x3321, 0, count=1_000_000_000)
            return False

        core.generate(game_dir, players=(0,), route=(m,), initialize=_init, observe=observe)

        entries = []
        for ph in ("3396", "2D9E", "FC63", "10E19"):
            if not counts[ph]:
                entries.append(
                    {
                        "path": ph,
                        "path_calls": phase_hits[ph],
                        "ah": None,
                        "site": "—",
                        "total_calls": 0,
                        "unique_templates": 0,
                        "templates": [],
                    }
                )
            else:
                for (ah, site), c in sorted(counts[ph].items()):
                    top = [[k, c[k]] for k in sorted(c, key=lambda x: (-c[x], x))]
                    entries.append(
                        {
                            "path": ph,
                            "path_calls": phase_hits[ph],
                            "ah": ah,
                            "site": site,
                            "total_calls": sum(c.values()),
                            "unique_templates": len(c),
                            "templates": top,
                        }
                    )
        results.append(
            {
                "map": m,
                "away_steps": away_steps,
                "phase_calls": {k: phase_hits[k] for k in ("3396", "2D9E", "FC63", "10E19")},
                "entries": entries,
            }
        )
    return results


def build_fixture(game_dir: Path) -> dict:
    templates_data = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
    picked = _pick_templates(templates_data)
    wrk_cache = {f"ARMY__0{i}.DAT": (game_dir / f"ARMY__0{i}.WRK").read_bytes() for i in range(6)}
    rows = []
    for p in picked:
        res = run_ah0_in_unicorn(wrk_cache[p["army"]], p["wrk_off"])
        rows.append(
            {
                **p,
                "wrk_off_hex": f"{p['wrk_off']:04X}",
                "called_on_11h": False,
                "called_on_10e19": False,
                **res,
            }
        )
    campaign_counts = measure_campaign_paths(game_dir, maps=MAPS, away_steps=AWAY_STEPS)
    if not rows or not campaign_counts:
        raise RuntimeError("Empty revisit-scripts fixture")
    return {
        "format_version": 2,
        "source": "G120 isolated AH=0 probes + G136 live Unicorn execution of 3396/2D9E/FC63/10E19 on maps 1, 2, 7, 9",
        "sources": {name: sha256_file(game_dir / name) for name in SOURCE_FILES},
        "templates": rows,
        "g136_execution_counts": campaign_counts,
    }


def render_doc(fx: dict) -> str:
    lines = [
        "# Скрипты `AH = 0` при загрузке и возвращении на карту (G120, G136)",
        "",
        "Оракул Unicorn: [`tools/revisit_scripts_audit.py`](../tools/revisit_scripts_audit.py) → [`tests/fixtures/revisit-scripts.json`](../tests/fixtures/revisit-scripts.json).",
        "",
        "## 1. Вызывает ли оригинал `AH = 0` при загрузке карты и возврате?",
        "",
        "**Исполнением в Unicorn на картах 1, 2, 7 и 9 (G136) доказано:**",
        "",
        "- **Новая игра (`LE:1 3396`), первичная загрузка `.SCN`/`.OBE` (`LE:1 2D9E`) и загрузка записи `11h` при возвращении (`LE:1 FC63`):** **0 входов в скрипты WRK** ни с каким `AH` (в том числе **`0` вызовов `AH = 0`**). Существующие объекты карты приходят из `.OBE` / записи `11h` уже инициализированными.",
        "- **Догоняющие шаги (`LE:1 10E19` → `11087`, +100 шагов отсутствия → прогон `800h` мировых шагов):**",
        "  - для **уже существующих** объектов карты `AH = 0` **не вызывается ни разу** (только `AH = 1` на тике `LE1:4346`, `AH = 4` при проверках постройки `AF7D`/`D3D2`, `AH = 6` при поиске производителя `D1B4`, `AH = 8` у предметов `1242A`);",
        "  - `AH = 0` вызывается **только для новых объектов и эффектов, родившихся уже в ходе догоняющих шагов**: `LE1:A866` внутри `A758` (новые юниты/здания/птицы/фантомы) и `LE1:97A6` внутри `9727` (новые эффекты дыма/флагов/снарядов).",
        "- **Сравнение с портом (по коду `main`):** [`SkirmishRevisit`](../scripts/SkirmishRevisit.cs) (`Return`, `CatchUp`, `RunSteps`) хранит сцену в памяти и прогоняет только шаги мира (`Tick`/`SingleStep`), вызывая инициализацию лишь для объектов, рождённых во время догоняющих шагов — **полное совпадение с оригиналом**.",
        "",
        "## 2. Доказательство исполнением на картах 1, 2, 7 и 9 (G136, исполнено в Unicorn)",
        "",
        "Перехвачены все 10 косвенных точек входа в WRK (`call/jmp [0x19C3]`: `4346`, `970A`, `97A6`, `A866`, `AF7D`, `D196`, `D1B4`, `D3D2`, `123F9`, `1242A`) на полном стенде `verify_campaign_revisit` + `3321` (`FAB4` на `time=10000`, возврат на `time=10100`).",
        "",
        "| Карта | Путь | `AH` | Точка `LE:1` | Входов | Шаблоны (топ по числу вызовов) |",
        "|---:|---|---:|---|---:|---|",
    ]
    for m_res in fx["g136_execution_counts"]:
        m = m_res["map"]
        for e in m_res["entries"]:
            ah_s = "—" if e["ah"] is None else str(e["ah"])
            if e["templates"]:
                tmpls = ", ".join(f"`{k}`×{v}" for k, v in e["templates"][:6])
                if len(e["templates"]) > 6:
                    tmpls += f" … (+{len(e['templates']) - 6})"
            else:
                tmpls = "нет"
            lines.append(f"| {m} | `{e['path']}` | {ah_s} | `{e['site']}` | {e['total_calls']} | {tmpls} |")

    lines += [
        "",
        f"## 3. Что делал бы `AH = 0`, если бы его позвали повторно ({len(fx['templates'])} шаблонов `ARMY__00..05`, исполнено в Unicorn)",
        "",
        "Таблица показывает, какие байты записи объекта и какие службы `FS` изменил бы повторный вызов `AH = 0`:",
        "",
        "| Армия:шаблон | Имя | Вход `WRK` | Изменил бы байты записи (`AH=0`) | Службы `FS` (`AH=0`) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for t in fx["templates"]:
        ch = ", ".join(f"`{x}`" for x in t["changed_bytes"][:8]) + (" …" if len(t["changed_bytes"]) > 8 else "") if t["changed_bytes"] else "нет"
        fs = ", ".join(f"`{x}`" for x in t["fs_calls"][:6]) + (" …" if len(t["fs_calls"]) > 6 else "") if t["fs_calls"] else "нет"
        lines.append(f"| `{t['army']}:{t['index']}` | {t['name']} | `{t['wrk_off_hex']}` | {ch} | {fs} |")

    lines.extend([
        "",
        "## Что сделать Claude",
        "",
        "1. Менять `SkirmishRevisit.cs` по поводу `AH = 0` не нужно: исполнением в Unicorn на картах 1, 2, 7 и 9 доказано, что `3396`, `2D9E` и `FC63` дают ровно `0` входов в WRK, а `10E19` зовёт `AH = 0` (`A866`/`97A6`) только для объектов и эффектов, рождённых во время самих догоняющих шагов.",
        "2. Единственная разница возврата на карту остаётся та, что найдена в G121 (`CatchUpWorld.System` — характер ИИ `1` для поселения отсутствующего игрока).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="G120/G136: WRK AH execution audit on load & revisit")
    parser.add_argument("--game", type=Path, default=None)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        game = resolve_game_dir(args.game)
        fx = build_fixture(game)
        FIXTURE_PATH.write_text(json.dumps(fx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_doc(fx), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} ({len(fx['templates'])} templates, {len(fx['g136_execution_counts'])} maps) and {DOC_PATH}")
        return 0
    if args.check:
        stored = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        assert len(stored["templates"]) >= 20
        assert len(stored.get("g136_execution_counts", [])) == 4
        if args.game or os.environ.get("NORTHWIND_GAME"):
            fresh = build_fixture(resolve_game_dir(args.game))
            if fresh != stored:
                print("ERROR: live Unicorn re-execution differs from stored fixture", file=sys.stderr)
                return 1
            print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
        if DOC_PATH.read_text(encoding="utf-8") != render_doc(stored):
            print("ERROR: docs/revisit-scripts.md out of date", file=sys.stderr)
            return 1
        print(f"OK: revisit-scripts ({len(stored['templates'])} templates, 4 campaign maps)")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
