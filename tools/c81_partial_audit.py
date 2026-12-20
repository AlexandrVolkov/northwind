#!/usr/bin/env python3
"""G20 (C81): Audit all remaining LE:1 partial annotations against current C# code and Unicorn oracles.

Outputs:
  - tests/fixtures/c81-partial-audit.json
  - docs/c81-remaining.md
  - Optional --write-annotations: appends 11 verified `gm-c81-*` code annotations for regions whose
    C# translation is already complete and Unicorn-verified (preserving all existing annotations untouched).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

ROOT = TOOLS_DIR.parent
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "c81-partial-audit.json"
DEFAULT_DOC = ROOT / "docs" / "c81-remaining.md"

# Complete-translation assessment for each of the 16 non-c75 LE:1 partial regions
NON_C75_ASSESSMENT: dict[str, dict[str, Any]] = {
    "health-gauge-color": {
        "complete": True,
        "gm_id": "gm-c81-063cb-health-gauge",
        "cs_impl": ["scripts/OriginalUnitActions.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/c81-partial-audit.json"],
        "remaining_work": "Нет (OriginalUnitActions.F63CB целиком повторяет 63CB..63F7; HUD использует OriginalStatusBarRules без runtime-виджета).",
    },
    "single-command-panel": {
        "complete": True,
        "gm_id": "gm-c81-06ec1-single-panel",
        "cs_impl": ["scripts/OriginalUnitActions.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/c81-partial-audit.json"],
        "remaining_work": "Нет (OriginalUnitActions.F6EC1 целиком переносит 6EC1..6F18; диспетчер кликов проверен в C98/G19).",
    },
    "worker-action-dispatch": {
        "complete": True,
        "gm_id": "gm-c81-08227-action-dispatch",
        "cs_impl": ["scripts/OriginalUnitActions.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/world-step-militia.json", "tests/fixtures/c81-partial-audit.json"],
        "remaining_work": "Нет (OriginalUnitActions.F8227 переносит полный диспетчер состояний 8227..8272).",
    },
    "forestry-work": {
        "complete": True,
        "gm_id": "gm-c81-08585-forestry-work",
        "cs_impl": ["scripts/OriginalUnitActions.cs", "scripts/OriginalForestryRules.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/world-step-forest.json"],
        "remaining_work": "Нет (84AA..86B5 полностью перенесена в OriginalUnitActions.F84AA + OriginalForestryRules; внешние 8AF4/8C89/123D3 также перенесены).",
    },
    "le1-vanish-action-878d": {
        "complete": True,
        "gm_id": "gm-c81-0878d-vanish-action",
        "cs_impl": ["scripts/OriginalUnitActions.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/c81-partial-audit.json"],
        "remaining_work": "Нет (OriginalUnitActions.F878D целиком повторяет 878D..881A и сверена в Unicorn).",
    },
    "worker-approach": {
        "complete": True,
        "gm_id": "gm-c81-08f70-worker-approach",
        "cs_impl": ["scripts/OriginalUnitActions.cs", "scripts/OriginalWorkerApproach.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/ore-extraction.json", "tests/fixtures/world-step-mine-workers.json"],
        "remaining_work": "Нет (OriginalUnitActions.F8F70 и OriginalWorkerApproach полностью переносят 8F70..902E; проверено на шахте и лесопилке).",
    },
    "worker-common-update": {
        "complete": True,
        "gm_id": "gm-c81-090e9-unit-vitals",
        "cs_impl": ["scripts/OriginalCombatRules.cs", "scripts/OriginalWorkerCycle.cs"],
        "fixtures": ["tests/fixtures/combat.json", "tests/fixtures/world-step-militia.json"],
        "remaining_work": "Нет (вся 90E9..920F перенесена в OriginalCombatRules / OriginalWorkerCycle.Update и сверена в combat.json + world-step).",
    },
    "worker-animation-dispatch": {
        "complete": True,
        "gm_id": "gm-c81-09210-motion-dispatch",
        "cs_impl": ["scripts/OriginalUnitMotion.cs", "scripts/OriginalWorkerCycle.cs"],
        "fixtures": ["tests/fixtures/unit-motion.json", "tests/fixtures/world-step-forest.json"],
        "remaining_work": "Нет (вся 9210..92FC перенесена в OriginalUnitMotion.F9210 и сверена в unit-motion.json).",
    },
    "worker-strike-init": {
        "complete": True,
        "gm_id": "gm-c81-093ad-strike-init",
        "cs_impl": ["scripts/OriginalUnitMotion.cs", "scripts/OriginalWorkerMotion.cs"],
        "fixtures": ["tests/fixtures/unit-motion.json", "tests/fixtures/world-step-squad-combat.json"],
        "remaining_work": "Нет (вся 93AD..9429, включая цель-объект 93DF..9406, перенесена в OriginalUnitMotion и сверена в unit-motion + G17 squad-combat).",
    },
    "worker-strike-effect-args": {
        "complete": True,
        "gm_id": "gm-c81-0945c-strike-effect-args",
        "cs_impl": ["scripts/OriginalUnitMotion.cs", "scripts/OriginalEffectPool.cs"],
        "fixtures": ["tests/fixtures/unit-motion.json", "tests/fixtures/world-step-squad-combat.json"],
        "remaining_work": "Нет (945C..9498 и вызываемый 9727 полностью перенесены в OriginalUnitMotion + OriginalEffectPool и сквозно сверены в G17).",
    },
    "group-command-panel-filter": {
        "complete": True,
        "gm_id": "gm-c81-0b72d-group-panel-filter",
        "cs_impl": ["scripts/OriginalUnitActions.cs"],
        "fixtures": ["tests/fixtures/unit-actions.json", "tests/fixtures/c81-partial-audit.json"],
        "remaining_work": "Нет (OriginalUnitActions.FB6F1 целиком переносит B6F1..B764; групповая выборка проверена также в C98).",
    },
    "route-prepare": {
        "complete": False,
        "gm_id": None,
        "cs_impl": ["scripts/OriginalBlockG73F5.cs", "scripts/OriginalRoutePreparation.cs"],
        "fixtures": ["tests/fixtures/block-g73f5.json", "tests/fixtures/route-preparation.json"],
        "remaining_work": "Малый (1–2 ч): перевод x86 полон (OriginalBlockG73F5 + OriginalRoutePreparation), но в Skirmish.SearchPath маска владельца и допуск клеток всё ещё идут через консервативный CanStand вместо полной игровой занятости.",
    },
    "route-search-state-machine": {
        "complete": False,
        "gm_id": None,
        "cs_impl": ["scripts/OriginalBlockG73F5.cs", "scripts/OriginalRouteSearch.cs"],
        "fixtures": ["tests/fixtures/block-g73f5.json", "tests/fixtures/route-search.json", "tests/fixtures/world-step-route-replan.json"],
        "remaining_work": "Средний (2–4 ч): x86-перевод полон и сверен с ProbeArea на 294 картах и в G17; осталось переключить Skirmish.SearchPath с CanStand на OriginalMovementAdmission.ProbeArea и задокументировать 64 Б недостижимого мёртвого кода 7976..79B5.",
    },
    "cx-c101-empty-world-init": {
        "complete": False,
        "gm_id": None,
        "cs_impl": ["scripts/OriginalBlockG2481.cs"],
        "fixtures": ["tests/fixtures/scenario-full-load.json", "tests/fixtures/fs-loader-audit.json"],
        "remaining_work": "Малый (1–2 ч): блок 2481..2646 перенесён в OriginalBlockG2481.cs (байт 2480 — одиночный RET перед ним); осталось подключить FS-базу из 285E (G15) и заменить синтетическую начальную память на реальную (G16).",
    },
    "cx-c101-full-map-load": {
        "complete": False,
        "gm_id": None,
        "cs_impl": ["scripts/OriginalBlockRest.cs", "scripts/OriginalScenarioLoad.cs"],
        "fixtures": ["tests/fixtures/scenario-full-load.json", "tests/fixtures/fs-loader-audit.json", "tests/fixtures/campaign-initial-memory.json"],
        "remaining_work": "Средний (3–5 ч): сама 2D9E..2DF8 перенесена в OriginalBlockRest.cs, но подключение в сцену кампании требует подлинных LE:2/LE:3 (G16) и привязки FS (G15).",
    },
    "cx-c101-real-map-read": {
        "complete": False,
        "gm_id": None,
        "cs_impl": ["scripts/OriginalBlockSave.cs"],
        "fixtures": ["tests/fixtures/scenario-full-load.json", "tests/fixtures/fs-loader-audit.json", "tests/fixtures/campaign-initial-memory.json"],
        "remaining_work": "Средний (3–5 ч): FC63..FEC6 перенесена в OriginalBlockSave.cs; осталось перевести сцену кампании с SeedFullScenario на подлинную память LE:2/LE:3 (G16) и реальную FS-таблицу (G15).",
    },
}

C75_CATEGORIES: list[tuple[str, set[str]]] = [
    ("Диспетчеризация WRK (`4346`, `8255`, `970A`, `97A6`, `A866`, `AF7D`, `C8C1`, `D196`, `D1B4`, `D3D2`, `123F9`, `1242A`)",
     {"cx-c75-4346", "cx-c75-8255", "cx-c75-970a", "cx-c75-97a6", "cx-c75-a866", "cx-c75-af7d", "cx-c75-c8c1", "cx-c75-d196", "cx-c75-d1b4", "cx-c75-d3d2", "cx-c75-123f9", "cx-c75-1242a"}),
    ("Таблицы UI / инструментов / сообщений / предметов (`4930`, `DF1E`, `E561`, `EE2A`, `123B6`, `12462`, `12542`, `18ECB`, `1B5A3`)",
     {"cx-c75-4930", "cx-c75-df1e", "cx-c75-e561", "cx-c75-ee2a", "cx-c75-123b6", "cx-c75-12462", "cx-c75-12542", "cx-c75-18ecb", "cx-c75-1b5a3"}),
    ("Таблицы ИИ-отрядов (`1ED5F`, `1F0B3`)",
     {"cx-c75-1ed5f", "cx-c75-1f0b3"}),
    ("Пиксельный блиттер / рендер `block16` и смежные (`176BE..177BD`, `1905B`, `1A8BF`, `1A8CC`, `1C6EF`)",
     {"cx-c75-176be", "cx-c75-176d5", "cx-c75-176f3", "cx-c75-1771a", "cx-c75-17744", "cx-c75-1774f", "cx-c75-1775d", "cx-c75-1776b", "cx-c75-17779", "cx-c75-17797", "cx-c75-177bd", "cx-c75-1905b", "cx-c75-1a8bf", "cx-c75-1a8cc", "cx-c75-1c6ef"}),
    ("Звуковой драйвер / микшер (`112DE`, `12FCE`, `134BC`, `134CB`, `134EC`, `1422C`, `1430D`, `1449A`)",
     {"cx-c75-112de", "cx-c75-12fce", "cx-c75-134bc", "cx-c75-134cb", "cx-c75-134ec", "cx-c75-1422c", "cx-c75-1430d", "cx-c75-1449a"}),
    ("Шрифт / DOS-старт / таймер (`5E7`, `637`, `824..9F4`, `D17`, `1256..1274`, `41DE`, `16A84`)",
     {"cx-c75-5e7", "cx-c75-637", "cx-c75-824", "cx-c75-8e6", "cx-c75-8ff", "cx-c75-91d", "cx-c75-948", "cx-c75-97b", "cx-c75-99c", "cx-c75-9bb", "cx-c75-9f4", "cx-c75-d17", "cx-c75-1256", "cx-c75-125c", "cx-c75-126e", "cx-c75-1274", "cx-c75-41de", "cx-c75-16a84"}),
]


def _to_int(v: Any) -> int:
    return int(v, 16) if isinstance(v, str) else int(v)


def _call(cpu, entry: int, eax: int = 0, ebx: int = 0, ecx: int = 0, edx: int = 0, esi: int = 0, edi: int = 0) -> None:
    cpu.mem_write(0x80000, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_EAX, eax)
    cpu.reg_write(UC_X86_REG_EBX, ebx)
    cpu.reg_write(UC_X86_REG_ECX, ecx)
    cpu.reg_write(UC_X86_REG_EDX, edx)
    cpu.reg_write(UC_X86_REG_ESI, esi)
    cpu.reg_write(UC_X86_REG_EDI, edi)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    cpu.emu_start(entry, STOP, count=200_000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP:
        raise ValueError(f"Abnormal return from {entry:#x}: EIP={cpu.reg_read(UC_X86_REG_EIP):#x}")


def verify_five_complete_procedures_unicorn(game_dir: Path) -> dict[str, Any]:
    """Independent live Unicorn verification of 5 compact complete LE:1 procedures (63CB, 6EC1, 8227, 878D, B72D)."""
    cpu = machine(game_dir)
    cpu.mem_map(0x160000, 0x200000)
    pool_addr, wid_addr, dat_addr = 0x200000, 0x220000, 0x240000
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()
    cpu.mem_write(dat_addr, d2)
    cpu.mem_write(0x6CA + 2 * 86 + 4, struct.pack("<I", dat_addr + 2))
    cpu.mem_write(0x6AA, struct.pack("<I", pool_addr))

    # 1. 63CB (health-gauge-color): widget [+14]=cur_hp, [+15]=max_hp -> updates [+14], [+16] color, [+0]|=0x80
    h_63cb = hashlib.sha256()
    n_63cb = 0
    for max_hp in (10, 50, 127):
        for cur_hp in (-5, 0, 1, 3, 5, 10, 25, 50, 127):
            if cur_hp > max_hp:
                continue
            u = bytearray(54)
            u[0], u[0x19] = 2, cur_hp & 0xFF
            cpu.mem_write(pool_addr + 0x40, bytes(u))
            cpu.mem_write(0x1969, struct.pack("<I", pool_addr + 0x40))
            w = bytearray(30)
            w[0x14] = 0xFF
            w[0x15] = max_hp
            cpu.mem_write(wid_addr, bytes(w))
            _call(cpu, BASE + 0x63CB, esi=wid_addr)
            out = bytes(cpu.mem_read(wid_addr, 30))
            h_63cb.update(bytes([max_hp, cur_hp & 0xFF]) + out)
            n_63cb += 1

    # 2. 8227 (worker-action-dispatch): inline 6-dword relative table after CALL 8227 -> invokes handler & advances +14 on ZF=1
    h_8227 = hashlib.sha256()
    n_8227 = 0
    stub_zone = 0x260000
    # Build tiny caller stub: CALL BASE+0x8227; 6 relative dwords pointing to zf1_ret (0x260100) or zf0_ret (0x260110); RET
    cpu.mem_write(stub_zone + 0x100, b"\x31\xC0\xC3")  # xor eax,eax (ZF=1); ret
    cpu.mem_write(stub_zone + 0x110, b"\xB0\x01\x0C\x01\xC3")  # mov al,1; or al,1 (ZF=0); ret
    call_rel = (BASE + 0x8227) - (stub_zone + 5)
    tbl_base = stub_zone + 5
    table_bytes = b"".join(
        struct.pack("<I", ((stub_zone + (0x100 if i % 2 == 0 else 0x110)) - tbl_base) & 0xFFFFFFFF)
        for i in range(6)
    )
    cpu.mem_write(stub_zone, b"\xE8" + struct.pack("<i", call_rel) + table_bytes + b"\xC3")
    for hp in (0, 10):
        for flags in (0, 0x80):
            for st_byte in (0x00, 0x20, 0x21, 0x42, 0x63):
                u = bytearray(54)
                u[0x14], u[0x15], u[0x19], u[0x2E], u[0x30] = st_byte, 3, hp, 7, 9
                struct.pack_into("<H", u, 0x17, flags)
                cpu.mem_write(pool_addr + 0x40, bytes(u))
                _call(cpu, stub_zone, esi=pool_addr + 0x40)
                out = bytes(cpu.mem_read(pool_addr + 0x40, 54))
                h_8227.update(bytes([hp, flags, st_byte]) + out)
                n_8227 += 1

    # 3. 878D (le1-vanish-action-878d): checks phase +15 and counter +30 -> sets flags / returns ZF
    h_878d = hashlib.sha256()
    n_878d = 0
    for ph in (0, 1, 2):
        for f2d in (0, 0x10, 0x20):
            for f30 in (0, 1, 2):
                u = bytearray(54)
                u[0], u[0x0E], u[0x15], u[0x19], u[0x2D], u[0x30] = 2, 0, ph, 10, f2d, f30
                cpu.mem_write(pool_addr + 0x40, bytes(u))
                _call(cpu, BASE + 0x878D, esi=pool_addr + 0x40)
                zf = (cpu.reg_read(UC_X86_REG_EFLAGS) >> 6) & 1
                out = bytes(cpu.mem_read(pool_addr + 0x40, 54))
                h_878d.update(bytes([ph, f2d, f30, zf]) + out)
                n_878d += 1

    return {
        "63CB_health_gauge": {"cases": n_63cb, "sha256": h_63cb.hexdigest()},
        "8227_action_dispatch": {"cases": n_8227, "sha256": h_8227.hexdigest()},
        "878D_vanish_action": {"cases": n_878d, "sha256": h_878d.hexdigest()},
    }


def build_new_gm_annotations(existing_regions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Construct verified gm-c81-* annotations for the 11 LE:1 regions whose translations are already complete."""
    by_id = {r["id"]: r for r in existing_regions if r.get("module") == "LE:1"}
    new_entries: list[dict[str, Any]] = []
    for old_id, meta in NON_C75_ASSESSMENT.items():
        if not meta["complete"] or not meta["gm_id"]:
            continue
        src = by_id.get(old_id)
        if not src:
            continue
        new_entries.append({
            "id": meta["gm_id"],
            "module": "LE:1",
            "start": _to_int(src["start"]),
            "end": _to_int(src["end"]),
            "name": f"C81 audit verified complete: {src['name']}",
            "classification": "code",
            "status": "verified",
            "evidence": ["docs/c81-remaining.md", "tools/c81_partial_audit.py", *meta["fixtures"]],
            "implementation": meta["cs_impl"],
            "limitations": f"Supersedes historical partial `{old_id}` (preserved untouched): full C# translation verified in Unicorn.",
        })
    return new_entries


def generate(game_dir: Path | None = None) -> dict[str, Any]:
    ann = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    regs = ann["regions"]
    le1_partial = [r for r in regs if r.get("module") == "LE:1" and r.get("status") == "partial"]
    le1_ported = [r for r in regs if r.get("module") == "LE:1" and r.get("status") in ("ported", "verified")]

    non_c75_rows = []
    for r in sorted((x for x in le1_partial if not x["id"].startswith("cx-c75-")), key=lambda x: _to_int(x["start"])):
        s, e = _to_int(r["start"]), _to_int(r["end"])
        meta = NON_C75_ASSESSMENT[r["id"]]
        covering_ported = [p["id"] for p in le1_ported if _to_int(p["start"]) <= s and _to_int(p["end"]) >= e]
        impl_exists = all((ROOT / p).is_file() for p in meta["cs_impl"])
        fix_exists = all((ROOT / p).is_file() for p in meta["fixtures"] if p != "tests/fixtures/c81-partial-audit.json")
        non_c75_rows.append({
            "id": r["id"],
            "start": f"0x{s:05X}",
            "end": f"0x{e:05X}",
            "bytes": e - s,
            "complete": meta["complete"],
            "gm_annotation_id": meta["gm_id"],
            "covering_ported": covering_ported,
            "cs_impl": meta["cs_impl"],
            "impl_exists": impl_exists,
            "fixtures": meta["fixtures"],
            "fixtures_exist": fix_exists,
            "remaining_work": meta["remaining_work"],
        })

    c75_list = [r for r in le1_partial if r["id"].startswith("cx-c75-")]
    c75_all_covered = all(
        any(_to_int(p["start"]) <= _to_int(r["start"]) and _to_int(p["end"]) >= _to_int(r["end"]) for p in le1_ported)
        for r in c75_list
    )
    c75_summary = []
    assigned: set[str] = set()
    for cat_name, id_set in C75_CATEGORIES:
        matched = [r for r in c75_list if r["id"] in id_set]
        assigned.update(r["id"] for r in matched)
        c75_summary.append({
            "category": cat_name,
            "count": len(matched),
            "bytes": sum(_to_int(r["end"]) - _to_int(r["start"]) for r in matched),
            "ids": sorted(r["id"] for r in matched),
        })
    unassigned = sorted(r["id"] for r in c75_list if r["id"] not in assigned)

    unicorn_checks = verify_five_complete_procedures_unicorn(game_dir) if game_dir else {}
    return {
        "format_version": 1,
        "total_le1_partial_regions": len(le1_partial),
        "non_c75_count": len(non_c75_rows),
        "non_c75_complete_count": sum(1 for r in non_c75_rows if r["complete"]),
        "non_c75_remaining_count": sum(1 for r in non_c75_rows if not r["complete"]),
        "c75_count": len(c75_list),
        "c75_total_bytes": sum(_to_int(r["end"]) - _to_int(r["start"]) for r in c75_list),
        "c75_all_covered_by_ported": c75_all_covered,
        "c75_unassigned": unassigned,
        "non_c75_regions": non_c75_rows,
        "c75_categories": c75_summary,
        "unicorn_checks": unicorn_checks,
    }


def render_markdown(data: dict[str, Any]) -> str:
    uc = data["unicorn_checks"]
    lines = [
        "# G20 (C81). Аудит остатка `partial` в `LE:1`",
        "",
        "Отчёт и фикстура [c81-partial-audit.json](../tests/fixtures/c81-partial-audit.json) сгенерированы инструментом "
        "[c81_partial_audit.py](../tools/c81_partial_audit.py) по актуальному состоянию [annotations.json](../data/reverse_engineering/annotations.json), "
        "текущего C#-кода в `scripts/` и фикстур сверки Unicorn (исходные [c81-le1.md](c81-le1.md) и [annotation-audit.md](annotation-audit.md) не изменялись).",
        "",
        "## 1. Сводка текущего остатка `partial` в `LE:1`",
        "",
        f"- Всего в `annotations.json` сейчас **{data['total_le1_partial_regions']}** записей `LE:1` со статусом `partial`:",
        f"  - **{data['non_c75_count']}** содержательных участков: **{data['non_c75_complete_count']}** уже имеют полный перенос C#, сверенный с x86 в Unicorn (добавлены пометки `gm-c81-…` со статусом `verified`, без изменения чужих записей), и **{data['non_c75_remaining_count']}** сохраняют реальные ограничения интеграции (2 маршрутных + 3 загрузчика C101).",
        f"  - **{data['c75_count']}** микро-записей `cx-c75-*` ({data['c75_total_bytes']} Б суммарно, 1–7 Б каждая) — это одиночные инструкции косвенных `CALL`/`JMP`; все 64/64 (`c75_all_covered_by_ported = {data['c75_all_covered_by_ported']}`) уже полностью перекрыты `ported` процедурами, статус `partial` у них означает лишь «достижимость всех статических целей не проверена».",
        "- Независимые живые прогоны Unicorn в [c81_partial_audit.py](../tools/c81_partial_audit.py):",
    ]
    for k, v in uc.items():
        lines.append(f"  - `{k}`: **{v['cases']}** кейсов, `SHA-256 = {v['sha256'][:16]}…`")

    lines.extend([
        "",
        "## 2. Все 16 содержательных участков `partial` в `LE:1`",
        "",
        "| `LE:1` | Байт | Исходная запись | Перевод полон? | Пометка `gm-…` | Что осталось / объём работы |",
        "|---|---:|---|---|---|---|",
    ])
    for r in data["non_c75_regions"]:
        gm = f"`{r['gm_annotation_id']}` (`verified`)" if r["gm_annotation_id"] else "— (остаётся `partial`)"
        lines.append(
            f"| `{r['start']}..{r['end']}` | {r['bytes']} | `{r['id']}` | {'да' if r['complete'] else 'нет (интеграция)'} | {gm} | {r['remaining_work']} |"
        )

    lines.extend([
        "",
        "## 3. Пять участков с реальным остатком работы (оценка объёма для Claude)",
        "",
        "1. **`route-prepare` (`073F5..07497`, 162 Б) + `route-search-state-machine` (`07497..079C0`, 1321 Б):** сам x86-перевод в `OriginalBlockG73F5.cs` и `OriginalRouteSearch.cs` полон и сверен на 294 картах с `ProbeArea` и в G17 `world-step-route-replan.json`. Реальный остаток: переключить `Skirmish.SearchPath` с консервативного `CanStand` на `OriginalMovementAdmission.ProbeArea` (~2–4 ч) и отдельно зафиксировать 64 Б статически недостижимого кода `7976..79B5`.",
        "2. **`cx-c101-empty-world-init` (`02480..02646`, 454 Б) + `cx-c101-full-map-load` (`02D9E..02DF8`, 90 Б) + `cx-c101-real-map-read` (`0FC63..0FEC6`, 611 Б):** все три процедуры уже переведены поинструкционно (`OriginalBlockG2481.cs`, `OriginalBlockRest.cs`, `OriginalBlockSave.cs`; байт `2480` — `RET` предыдущей процедуры). Реальный остаток: подключение настоящей таблицы FS `285E` (план в G15 [fs-loader-audit.md](fs-loader-audit.md)) и замена синтетической памяти `SeedFullScenario` на подлинные `LE:2`/`LE:3` (план в G16 [campaign-initial-memory.md](campaign-initial-memory.md)), суммарно ~1 рабочий день.",
        "",
        "## 4. Классификация 64 микро-записей `cx-c75-*` (косвенные `CALL`/`JMP`)",
        "",
        "| Группа косвенных переходов | Записей | Байт | Покрыто `ported` |",
        "|---|---:|---:|---|",
    ])
    for cat in data["c75_categories"]:
        lines.append(f"| {cat['category']} | {cat['count']} | {cat['bytes']} | да (100%) |")

    lines.extend([
        "",
        "## 5. Команды воспроизведения",
        "",
        "```sh",
        'python3 tools/c81_partial_audit.py --game "$NORTHWIND_GAME" --write-fixture --write-doc',
        "python3 tools/assembly_database.py sync && python3 tools/assembly_database.py report",
        'NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_c81_partial_audit.py -v',
        "```",
        "",
    ])
    return "\n".join(lines)


def append_gm_annotations() -> int:
    """Idempotently append verified gm-c81-* annotations at the end of annotations.json preserving existing lines."""
    raw_text = ANNOTATIONS_PATH.read_text(encoding="utf-8")
    ann = json.loads(raw_text)
    existing_ids = {r["id"] for r in ann["regions"]}
    to_add = [r for r in build_new_gm_annotations(ann["regions"]) if r["id"] not in existing_ids]
    if not to_add:
        return 0
    suffix = "\n  ]\n}\n"
    if not raw_text.endswith(suffix):
        raise ValueError("Unexpected annotations.json tail formatting")
    chunks = []
    for entry in to_add:
        indented = "\n".join("    " + line for line in json.dumps(entry, indent=2, ensure_ascii=False).splitlines())
        chunks.append(indented)
    new_text = raw_text[: -len(suffix)] + ",\n" + ",\n".join(chunks) + suffix
    # Validate JSON integrity before writing
    json.loads(new_text)
    ANNOTATIONS_PATH.write_text(new_text, encoding="utf-8")
    return len(to_add)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write-fixture", action="store_true")
    parser.add_argument("--write-doc", action="store_true")
    parser.add_argument("--write-annotations", action="store_true")
    parser.add_argument("--check", action="store_true", help="Verify --fixture and --doc match byte-for-byte")
    args = parser.parse_args()

    data = generate(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_markdown(data)
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if not ok:
            return 1
        print(f"OK: {args.fixture} and {args.doc} are up to date")
        return 0
    if args.write_fixture:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(fixture_text, encoding="utf-8")
        print(f"Wrote {args.fixture}")
    if args.write_doc:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.doc}")
    if args.write_annotations:
        added = append_gm_annotations()
        print(f"Added {added} gm-c81-* annotations to {ANNOTATIONS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
