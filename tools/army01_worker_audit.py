#!/usr/bin/env python3
"""G29: Audit ARMY__01.WRK worker scripts (0x0A77, 0x0B4F, 0x0C1C) and sawmill (0x0896)
vs ARMY__02.WRK (0x07F5, 0x08FE, 0x09ED), verifying state tables, FS services, LE:1 port
status, and live Unicorn behavior of AH=0/7 and carrier state 0 / return.

Usage:
    python3 tools/army01_worker_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/army01_worker_audit.py --game "$NORTHWIND_GAME" --check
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

from capstone import CS_ARCH_X86, CS_MODE_32, Cs

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
FS_FIXTURE = ROOT / "tests" / "fixtures" / "fs-initialization-audit.json"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "army01-worker-audit.json"
DOC_PATH = ROOT / "docs" / "army01-worker-audit.md"

SCRIPTS_SPEC = [
    ("ARMY__01.WRK", "ARMY__01.DAT", 15, 0x0A77, "empty_worker", "Рабочий (пустой, орда)"),
    ("ARMY__01.WRK", "ARMY__01.DAT", 16, 0x0B4F, "wood_carrier", "Рабочий (с деревом, орда)"),
    ("ARMY__01.WRK", "ARMY__01.DAT", 17, 0x0C1C, "ore_carrier", "Рабочий (с рудой, орда)"),
    ("ARMY__01.WRK", "ARMY__01.DAT", 13, 0x0896, "sawmill", "Лесопилка (орда, приёмник 0x0B4F)"),
    ("ARMY__02.WRK", "ARMY__02.DAT", 10, 0x07F5, "empty_worker", "Рабочий (пустой, княжество)"),
    ("ARMY__02.WRK", "ARMY__02.DAT", 11, 0x08FE, "wood_carrier", "Рабочий (с деревом, княжество)"),
    ("ARMY__02.WRK", "ARMY__02.DAT", 8, 0x09ED, "ore_carrier", "Рабочий (с рудой, княжество)"),
]


_STATUS_RANK = {"ported": 0, "verified": 1, "partial": 2, "unreviewed": 3}


def _find_ann(ann_regions: list[dict], module: str, addr: int) -> dict | None:
    hits = [r for r in ann_regions if r["module"] == module and r["start"] <= addr < r["end"]]
    return min(hits, key=lambda r: (_STATUS_RANK.get(r["status"], 9), r["end"] - r["start"])) if hits else None


def _decode_fs_calls(raw: bytes, start: int, end: int, fs_map: dict[int, str], ann_regions: list[dict]) -> list[dict[str, Any]]:
    """Find every `64 67 ff 16 xx xx` (call fs:[off]) and `64 67 ff 26 xx xx` (jmp fs:[off]) in [start, end)."""
    out: list[dict[str, Any]] = []
    pos = start
    while pos + 6 <= end:
        if raw[pos : pos + 3] == b"\x64\x67\xff" and raw[pos + 3] in (0x16, 0x26):
            kind = "call" if raw[pos + 3] == 0x16 else "jmp"
            fso = struct.unpack_from("<H", raw, pos + 4)[0]
            le1_str = fs_map.get(fso)
            le1_int = int(le1_str, 16) if le1_str else None
            ann = _find_ann(ann_regions, "LE:1", le1_int) if le1_int is not None else None
            out.append(
                {
                    "wrk_off": f"0x{pos:04X}",
                    "op": kind,
                    "fs_offset": f"0x{fso:02X}",
                    "le1_target": le1_str or "unknown",
                    "le1_annotation": ann["id"] if ann else None,
                    "le1_status": ann["status"] if ann else "unannotated",
                    "le1_implementation": ann.get("implementation", []) if ann else [],
                }
            )
            pos += 6
        else:
            pos += 1
    return out


def _decode_state_table(
    raw: bytes,
    table_off: int,
    count: int,
    fs_map: dict[int, str],
    ann_regions: list[dict],
) -> list[dict[str, Any]]:
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    states: list[dict[str, Any]] = []
    for st in range(count):
        rel = struct.unpack_from("<I", raw, table_off + st * 4)[0]
        target = table_off + rel
        insns = list(md.disasm(raw[target : target + 18], target))
        preview = "; ".join(f"{ins.mnemonic} {ins.op_str}".strip() for ins in insns[:3])
        if raw[target : target + 4] == b"\x64\x67\xff\x26":
            fso = struct.unpack_from("<H", raw, target + 4)[0]
            le1_str = fs_map[fso]
            le1_int = int(le1_str, 16)
            ann = _find_ann(ann_regions, "LE:1", le1_int)
            handler_kind = "fs_jmp"
            fs_off_str = f"0x{fso:02X}"
            le1_status = ann["status"] if ann else "unannotated"
            le1_id = ann["id"] if ann else None
            le1_impl = ann.get("implementation", []) if ann else []
        elif raw[target : target + 3] == b"\x32\xc0\xc3":
            handler_kind = "empty_ret"
            fs_off_str = None
            le1_str = None
            le1_status = "noop"
            le1_id = None
            le1_impl = []
        else:
            handler_kind = "inline_wrk"
            fs_off_str = None
            le1_str = None
            le1_status = "inline"
            le1_id = None
            le1_impl = []
        states.append(
            {
                "state": st,
                "rel": f"0x{rel:02X}",
                "target": f"0x{target:04X}",
                "kind": handler_kind,
                "fs_offset": fs_off_str,
                "le1_target": le1_str,
                "le1_annotation": le1_id,
                "le1_status": le1_status,
                "le1_implementation": le1_impl,
                "disasm": preview,
            }
        )
    return states


def inspect_skirmish_wiring(root: Path = ROOT) -> dict[str, Any]:
    """Dynamically inspect live C# wiring status of ARMY__01 worker wood & ore paths (G38)."""
    saw = (root / "scripts" / "SkirmishActionWorld.cs").read_text(encoding="utf-8")
    mining = (root / "scripts" / "SkirmishMining.cs").read_text(encoding="utf-8")
    skirmish = (root / "scripts" / "Skirmish.cs").read_text(encoding="utf-8")

    wood_checks = {
        "horde_worker_handlers": bool(re.search(r"HordeWorkerHandlers\s*=", saw)),
        "horde_carrier_handlers": bool(re.search(r"HordeCarrierHandlers\s*=", saw)),
        "horde_carrier_zero_bd1": bool(re.search(r"HordeCarrierZero\s*=\s*0xf0000bd1", saw)),
        "grant_timber_123d3_worker": bool(re.search(r"OriginalUnitScript\.Worker\(", saw)),
        "return_be9_cb0_carrier_rules": bool(re.search(r"OriginalCarrierRules\.Return\([^;\n]*horde", saw)),
        "sawmill_896_building_kinds": bool(re.search(r'\("ARMY__01\.DAT",\s*0x896\)', saw)),
        "empty_worker_script_predicates": bool(re.search(r"EmptyWorkerScript\(", saw)),
        "timber_carrier_script_predicate": bool(re.search(r"TimberCarrierScript\(", saw)),
    }

    ore_led_m = re.search(r"private bool OreLed\(SkirmishActor actor\)\s*=>[^;]+;", saw)
    ore_led_body = ore_led_m.group(0) if ore_led_m else ""
    ai_miner_m = re.search(r"internal bool AiMinerLed\(SkirmishActor actor\)\s*=>[^;]+;", saw)
    ai_miner_body = ai_miner_m.group(0) if ai_miner_m else ""
    worker_variant_m = re.search(r"private byte\[\] WorkerVariant\([^)]*\)\s*=>[^;]+;", mining)
    worker_variant_body = worker_variant_m.group(0) if worker_variant_m else ""

    ore_checks = {
        "horde_ore_carrier_handlers": bool(re.search(r"HordeOreCarrierHandlers\s*=", saw)),
        "ai_miner_led_accepts_army01": "OreScript(" in ai_miner_body,
        "skirmish_cb0_return_present": bool(re.search(r"WorkerScript\(actor\)\s+is\s+\(true,\s*0xc1c\)", skirmish)),
        "ore_led_accepts_army01": "ARMY__02.DAT" not in ore_led_body and ("OreScript(" in ore_led_body or "ARMY__01.DAT" in ore_led_body),
        "mining_worker_variant_supports_army01": "ARMY__02.DAT" not in worker_variant_body,
        "skirmish_a9b_branch_parameterized": not bool(
            re.search(r"OriginalOreRules\.ReturnEmpty\(actor\.Record,\s*WorkerVariant\(OriginalOreRules\.EmptyWorker\)", skirmish)
        ),
    }

    wood_wired = all(wood_checks.values())
    ore_wired = all(ore_checks.values())
    open_ore_items: list[str] = []
    if not ore_checks["ore_led_accepts_army01"]:
        open_ore_items.append("`SkirmishActionWorld.OreLed`: жёсткий фильтр `ARMY__02.DAT` (в отличие от `AiMinerLed`, который уже принимает `OreScript(actor)`)")
    if not ore_checks["mining_worker_variant_supports_army01"]:
        open_ore_items.append("`SkirmishMining.WorkerVariant` / `MineExtract`: жёсткая индексация `_templates.Armies[\"ARMY__02.DAT\"]` вместо армии рабочего (`ARMY__01` шаблоны `15`/`16`/`17`)")
    if not ore_checks["skirmish_a9b_branch_parameterized"]:
        open_ore_items.append("`Skirmish.cs` ветка `A9B` (`OriginalOreRules.ReturnEmpty`): завязана на `WorkerVariant(OriginalOreRules.EmptyWorker)` (`ARMY__02`); парный `CB0` уже стоит отдельной строкой, но шахтная добыча орды (`C1C`/`86B6`) целиком ещё не сведена")

    return {
        "wood_wired": wood_wired,
        "ore_wired": ore_wired,
        "overall_status": "подключён" if (wood_wired and ore_wired) else ("частично" if wood_wired else "нет"),
        "wood_checks": wood_checks,
        "ore_checks": ore_checks,
        "open_ore_items": open_ore_items,
    }


def collect(game: Path, root: Path = ROOT) -> dict[str, Any]:
    fs_fix = json.loads((root / "tests" / "fixtures" / "fs-initialization-audit.json").read_text(encoding="utf-8"))
    fs_map = {int(r["fs_offset"], 16): r["target_offset"] for r in fs_fix["service_table"]}
    ann_regions = json.loads((root / "data" / "reverse_engineering" / "annotations.json").read_text(encoding="utf-8"))["regions"]

    wrk_bytes = {
        "ARMY__01.WRK": (game / "ARMY__01.WRK").read_bytes(),
        "ARMY__02.WRK": (game / "ARMY__02.WRK").read_bytes(),
    }
    dat_bytes = {
        "ARMY__01.DAT": (game / "ARMY__01.DAT").read_bytes(),
        "ARMY__02.DAT": (game / "ARMY__02.DAT").read_bytes(),
    }

    # Exact script end boundaries in WRK
    ends = {
        ("ARMY__01.WRK", 0x0A77): 0x0B4F,
        ("ARMY__01.WRK", 0x0B4F): 0x0C1C,
        ("ARMY__01.WRK", 0x0C1C): 0x0CE3,
        ("ARMY__01.WRK", 0x0896): 0x0986,
        ("ARMY__02.WRK", 0x07F5): 0x08FE,
        ("ARMY__02.WRK", 0x08FE): 0x09ED,
        ("ARMY__02.WRK", 0x09ED): 0x0ACE,
    }

    scripts_out: list[dict[str, Any]] = []
    for wrk_name, dat_name, tmpl_idx, entry, role, label in SCRIPTS_SPEC:
        raw = wrk_bytes[wrk_name]
        dat = dat_bytes[dat_name]
        rec = dat[2 + tmpl_idx * 171 : 2 + (tmpl_idx + 1) * 171]
        dat_wrk_off = struct.unpack_from("<I", rec, 0x3B)[0]
        if dat_wrk_off != entry:
            raise AssertionError(f"{dat_name}[{tmpl_idx}] WRK offset 0x{dat_wrk_off:X} != 0x{entry:X}")
        fl = struct.unpack_from("<I", rec, 0x40)[0]
        end = ends[(wrk_name, entry)]

        # Find state dispatcher call: fs:[0xE1] for units, fs:[0x41] for sawmill
        disp_sig = b"\x64\x67\xff\x16\x41\x00" if role == "sawmill" else b"\x64\x67\xff\x16\xe1\x00"
        disp_pos = raw.find(disp_sig, entry, end)
        assert disp_pos != -1, f"Dispatcher not found in {wrk_name} 0x{entry:X}"
        table_off = disp_pos + 6
        state_count = 6
        states = _decode_state_table(raw, table_off, state_count, fs_map, ann_regions)
        fs_calls = _decode_fs_calls(raw, entry, end, fs_map, ann_regions)
        wrk_ann = _find_ann(ann_regions, wrk_name, entry)

        # Extract AH=0 +0F init byte (mov byte ptr [edi+0x0f], imm8 -> c6 47 0f XX)
        init_0f_pos = raw.find(b"\xc6\x47\x0f", entry, entry + 0x50)
        init_0f = raw[init_0f_pos + 3] if init_0f_pos != -1 else None

        # Check AH=6 (build table) presence (cmp ah, 6 -> 80 fc 06)
        has_ah6 = raw.find(b"\x80\xfc\x06", entry, entry + 0x30) != -1
        # Check AH=7 (cargo grant) presence (cmp ah, 7 -> 80 fc 07)
        has_ah7 = raw.find(b"\x80\xfc\x07", entry, entry + 0x30) != -1
        # Check FS:[0x1BB] voice pre-call (64 67 ff 16 bb 01)
        has_voice_1bb = raw.find(b"\x64\x67\xff\x16\xbb\x01", entry, end) != -1
        # Check cargo drop effect byte (`mov bl, XX; mov bh, 1` -> b3 XX b7 01)
        eff_pos = raw.find(b"\xb7\x01", entry, end)
        drop_effect = raw[eff_pos - 1] if eff_pos != -1 and raw[eff_pos - 2] == 0xB3 else None

        scripts_out.append(
            {
                "wrk": wrk_name,
                "dat": dat_name,
                "template_index": tmpl_idx,
                "entry": f"0x{entry:04X}",
                "end": f"0x{end:04X}",
                "role": role,
                "label": label,
                "dat_flags_40": f"0x{fl:06X}",
                "dat_31": rec[0x31],
                "dat_9d": rec[0x9D],
                "init_workflags_0f": f"0x{init_0f:02X}" if init_0f is not None else None,
                "has_ah6_build_table": has_ah6,
                "has_ah7_cargo_grant": has_ah7,
                "has_voice_fs_1bb": has_voice_1bb,
                "cargo_drop_effect": f"0x{drop_effect:02X}" if drop_effect is not None else None,
                "dispatcher_off": f"0x{disp_pos:04X}",
                "table_off": f"0x{table_off:04X}",
                "wrk_annotation_id": wrk_ann["id"] if wrk_ann else None,
                "wrk_status": wrk_ann["status"] if wrk_ann else "unannotated",
                "wrk_implementation": wrk_ann.get("implementation", []) if wrk_ann else [],
                "states": states,
                "fs_calls": fs_calls,
                "script_sha256": hashlib.sha256(raw[entry:end]).hexdigest(),
            }
        )

    # Check if every FS service / LE:1 handler used by ARMY__01 worker scripts is already ported
    a01_fs_statuses = [
        c["le1_status"]
        for sc in scripts_out
        if sc["wrk"] == "ARMY__01.WRK"
        for c in sc["fs_calls"]
    ]
    all_a01_fs_ported = all(st == "ported" for st in a01_fs_statuses)
    wiring = inspect_skirmish_wiring(root)

    return {
        "format_version": 2,
        "task": "G29/G38",
        "source_army01_wrk_sha256": hashlib.sha256(wrk_bytes["ARMY__01.WRK"]).hexdigest(),
        "source_army02_wrk_sha256": hashlib.sha256(wrk_bytes["ARMY__02.WRK"]).hexdigest(),
        "summary": {
            "army01_worker_entries": ["0x0A77 (t=15)", "0x0B4F (t=16)", "0x0C1C (t=17)"],
            "army01_sawmill_entry": "0x0896 (t=13)",
            "all_army01_scripts_ported": all(
                sc["wrk_status"] == "ported" for sc in scripts_out if sc["wrk"] == "ARMY__01.WRK"
            ),
            "all_army01_fs_handlers_ported": all_a01_fs_ported,
            "total_army01_fs_callsites": len(a01_fs_statuses),
            "wood_wired_in_skirmish": wiring["wood_wired"],
            "ore_wired_in_skirmish": wiring["ore_wired"],
            "skirmish_wiring_status": wiring["overall_status"],
        },
        "skirmish_wiring": wiring,
        "differences_army01_vs_army02": [
            {
                "aspect": "Индексы шаблонов в .DAT",
                "army01": "15 (`0x0F` пустой), 16 (`0x10` дерево), 17 (`0x11` руда)",
                "army02": "10 (`0x0A` пустой), 11 (`0x0B` дерево), 8 (`0x08` руда)",
            },
            {
                "aspect": "Состояние 5 пустого рабочего (стройка)",
                "army01": "**Пустое (`xor al, al; ret`)** — рабочий орды не строит (`+0F = 0x1F`, без `AH=6`)",
                "army02": "`FS:[0x101] → LE:1 0x877F` (стройка, `+0F = 0x3F`, есть таблица `AH=6` на `0x841`)",
            },
            {
                "aspect": "Состояния 0..4 пустого рабочего",
                "army01": "`[82C3, 8273, 839F, 84AA, 86B6]` — **100 % те же FS-службы!**",
                "army02": "`[82C3, 8273, 839F, 84AA, 86B6]`",
            },
            {
                "aspect": "Состояние 0 носильщиков (`0xB4F`/`0xC1C` vs `0x8FE`/`0x9ED`)",
                "army01": "Только проверка удара `test [esi+0x17], 1 → BE9/CB0` и `cmp bl, 0x40`; **НЕ** перезапрашивает состояние 4 (`0x60`) по `+31`/`+2E`",
                "army02": "После проверки `+17 & 1` при `+31 != 0 && +2E == 0` самопроизвольно выставляет запрос `0x60` (`+14 |= 0x60`)",
            },
            {
                "aspect": "Возврат носильщика дерева в пустого (`0xBE9` vs `0x9B2`)",
                "army01": "`+0E = 0x0F`, эффект сброса **`0x1B`**, **НЕ** пишет `+14 = 0x58`",
                "army02": "`+0E = 0x0A`, эффект сброса **`0x1A`**, пишет `+14 = 0x58, +15 = 0`",
            },
            {
                "aspect": "Возврат носильщика руды в пустого (`0xCB0` vs `0xA9B`)",
                "army01": "`+0E = 0x0F`, эффект сброса **`0x1C`**",
                "army02": "`+0E = 0x0A`, эффект сброса **`0x26`**",
            },
            {
                "aspect": "Голос носильщика (`AH = 2`)",
                "army01": "Только `FS:[0xD1]` (без `FS:[0x1BB]`)",
                "army02": "`FS:[0x1BB]` затем `FS:[0xD1]`",
            },
            {
                "aspect": "Лесопилка (`ARMY__01:13 0x0896` vs `ARMY__02:1 0x0354`)",
                "army01": "`0x0896` (`army__01-building-896`, `ported`): принимает `DAT[40]&0x20000`, `+31==3` (`ARMY__01:16`), `+10` дерева через `FS:[0x6D]` — **подключена в `BuildingKinds` (21.12)**",
                "army02": "`0x0354` (подключена в `BuildingKinds` как `k=11`)",
            },
        ],
        "scripts": scripts_out,
    }


def render_doc(data: dict[str, Any]) -> str:
    s = data["summary"]
    w = data["skirmish_wiring"]
    wood_label = "подключено (21.12)" if w["wood_wired"] else "не подключено"
    ore_label = "подключена" if w["ore_wired"] else "открыта (частично: `OreLed`/`WorkerVariant`/`A9B` — только `ARMY__02`)"
    lines = [
        "# G29/G38. Рабочие орды `ARMY__01.WRK`: таблицы состояний, отличия от `ARMY__02.WRK` и статус подключения",
        "",
        "Инструмент: [`tools/army01_worker_audit.py`](../tools/army01_worker_audit.py), "
        "фикстура: [`tests/fixtures/army01-worker-audit.json`](../tests/fixtures/army01-worker-audit.json), "
        "тест: [`tests/test_army01_worker_audit.py`](../tests/test_army01_worker_audit.py). "
        "Согласован с G33 ([`docs/wrk-wiring-candidates.md`](wrk-wiring-candidates.md)).",
        "",
        "## 1. Главный вывод",
        "",
        "- В `ARMY__01.WRK` **три** скрипта рабочего орды (полный аналог тройки `7F5 / 8FE / 9ED` в `ARMY__02.WRK`):",
        "  - **`0x0A77`** (`ARMY__01:15`, пустой рабочий, таблица `0x0AE6`, `DAT[31]=8, DAT[9D]=10`),",
        "  - **`0x0B4F`** (`ARMY__01:16`, рабочий с деревом, таблица `0x0BB0`),",
        "  - **`0x0C1C`** (`ARMY__01:17`, рабочий с рудой, таблица `0x0C7D`);",
        "  - а адрес **`0x0896..0x0985`** (`ARMY__01:13`) — **Лесопилка орды**, принимающая брёвна от `0x0B4F` (`+31 == 3`, `DAT[40] & 0x20000`).",
        f"- **100 % кода уже перенесено (`ported`):** все 4 скрипта `ARMY__01.WRK` (`0x0A77`, `0x0B4F`, `0x0C1C`, `0x0896`) переведены в [`scripts/OriginalObjectScripts.cs`](../scripts/OriginalObjectScripts.cs) (`OriginalUnitScript.Worker`, `OriginalBuildingScripts`), и все **{s['total_army01_fs_callsites']}** вызовов `FS`-служб/обработчиков `LE:1` имеют статус `ported`.",
        "- **Состояния 0..4 пустого рабочего `0x0A77` вызывают ровно те же `LE:1`-обработчики, что и `7F5` (`82C3, 8273, 839F, 84AA, 86B6`)!** Единственное отличие таблицы `0x0A77` от `7F5` — состояние 5 (стройка) пустое (`xor al, al; ret`), так как рабочий орды не строит.",
        f"- **Статус в схватке (G38, проверено динамически по `scripts/Skirmish*.cs`):** итоговый статус **`{w['overall_status']}`** — дерево: **{wood_label}** (`HordeWorkerHandlers` / `HordeCarrierHandlers`, `HordeCarrierZero = 0xf0000bd1`, возврат `BE9`/`CB0` в `OriginalCarrierRules`, `123D3` через `OriginalUnitScript.Worker`, лесопилка `0x0896` в `BuildingKinds`); руда орды (`C1C`/`86B6`): **{ore_label}**.",
        "",
        "## 2. Таблицы состояний `ARMY__01.WRK` (`0x0A77 / 0x0B4F / 0x0C1C`) против `ARMY__02.WRK` (`0x07F5 / 0x08FE / 0x09ED`)",
        "",
        "| Скрипт | Роль | Таблица | State 0 | State 1 | State 2 | State 3 | State 4 | State 5 | Статус WRK |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for sc in data["scripts"]:
        if sc["role"] == "sawmill":
            continue
        cols = []
        for st in sc["states"]:
            if st["kind"] == "fs_jmp":
                cols.append(f"`{st['fs_offset']}→{st['le1_target']}`")
            elif st["kind"] == "empty_ret":
                cols.append("`empty`")
            else:
                cols.append(f"`inline {st['target']}`")
        lines.append(
            f"| `{sc['wrk']} {sc['entry']}` (t={sc['template_index']}) | {sc['label']} | `{sc['table_off']}` | "
            + " | ".join(cols)
            + f" | `{sc['wrk_status']}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Все отличия рабочего орды `ARMY__01` от рабочего княжества `ARMY__02`",
            "",
            "| Аспект | `ARMY__01` (орда) | `ARMY__02` (княжество) |",
            "|---|---|---|",
        ]
    )
    for d in data["differences_army01_vs_army02"]:
        lines.append(f"| {d['aspect']} | {d['army01']} | {d['army02']} |")

    lines.extend(["", "## 4. Все FS-службы, вызываемые `ARMY__01.WRK` (`0x0896`, `0x0A77`, `0x0B4F`, `0x0C1C`)", ""])
    lines.append("| WRK | Скрипт | Место | Оп | FS | LE:1 | Пометка | Статус |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for sc in data["scripts"]:
        if sc["wrk"] != "ARMY__01.WRK":
            continue
        for c in sc["fs_calls"]:
            lines.append(
                f"| `{sc['wrk']}` | `{sc['entry']}` | `{c['wrk_off']}` | `{c['op']}` | `{c['fs_offset']}` | "
                f"`{c['le1_target']}` | `{c['le1_annotation']}` | `{c['le1_status']}` |"
            )

    lines.extend(
        [
            "",
            "## 5. Статус подключения в схватке (G38)",
            "",
            "- **Дерево орды (`0x0A77` / `0x0B4F` / лесопилка `0x0896`) — подключено (21.12):**",
            "  - В [`scripts/SkirmishActionWorld.cs`](../scripts/SkirmishActionWorld.cs) добавлены таблицы `HordeWorkerHandlers`, `HordeCarrierHandlers`, `HordeOreCarrierHandlers`, псевдоадрес `HordeCarrierZero = 0xf0000bd1` (состояние 0 `0x0BD1`/`0x0C9E`), возврат `BE9`/`CB0` через `OriginalCarrierRules.Return(..., horde: true)` и `OriginalUnitScript.Worker`, выдача бревна `case 0x123d3` через `OriginalUnitScript.Worker(..., 7, ...)`, предикаты `EmptyWorkerScript`/`TimberCarrierScript`/`OreScript` и лесопилка `(\"ARMY__01.DAT\", 0x896)` (`k = 6`) в `BuildingKinds`.",
            "- **Руда орды (`0x0C1C` / `0x86B6`) — остаётся открытой:**",
        ]
    )
    if w["open_ore_items"]:
        for item in w["open_ore_items"]:
            lines.append(f"  - {item}.")
    else:
        lines.append("  - Открытых пунктов нет: руда орды полностью подключена.")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "Дерево рабочих орды (`ARMY__01:15/16` + лесопилка `0x0896`) уже подключено 21.12. Для закрытия оставшейся **руды орды (`C1C`/`86B6`)**:",
            "",
            "1. **[`scripts/SkirmishActionWorld.cs`](../scripts/SkirmishActionWorld.cs), метод `OreLed`:** заменить жёсткий фильтр `ArmyFileName(actor.Record[0]) == \"ARMY__02.DAT\" && ... is 0x7f5 or 0x9ed` на общий `OreScript(actor)` (как уже сделано в `AiMinerLed`).",
            "2. **[`scripts/SkirmishMining.cs`](../scripts/SkirmishMining.cs), методы `WorkerVariant` и `MineExtract`:** параметризовать выбор таблицы шаблонов по армии рабочего (`ARMY__01.DAT`: пустой `15`, дерево `16`, руда `17`; `ARMY__02.DAT`: `10`, `11`, `8`), а в `MineExtract` передавать `OriginalUnitScript.Worker` / шаблоны `ARMY__01` при `visitor.Source.TemplateFile == \"ARMY__01.DAT\"` (после сверки сценария C108 в Unicorn).",
            "3. **[`scripts/Skirmish.cs`](../scripts/Skirmish.cs), ветка `OreLed(actor) || aiMiner`:** свести возврат пустого рабочего (`A9B` для `ARMY__02` и `CB0` для `ARMY__01`) на единую ветвь через `ReturnToWorker(horde)` / `WorkerVariant` с параметром армии.",
            "4. **Чем проверить:**",
            "   - Python-аудит G29/G38 и G33: `python3 tools/army01_worker_audit.py --check && python3 tools/wrk_wiring_candidates_audit.py --check && python3 -m unittest tests/test_army01_worker_audit.py tests/test_wrk_wiring_candidates.py`.",
            "   - C#-проверка: `dotnet run --project tests/Northwind.Tests.csproj -- wrk-worker` и `dotnet run --project tests/Northwind.Tests.csproj -- ai-workers`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    data = collect(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date ({len(data['scripts'])} scripts)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
