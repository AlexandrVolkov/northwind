#!/usr/bin/env python3
"""G68: build B07 story-object wiring packs with >=50 real Unicorn cases each."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_CS,
    UC_X86_REG_DS,
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_ES,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
    UC_X86_REG_FS,
    UC_X86_REG_GDTR,
    UC_X86_REG_SS,
)

ROOT = Path(__file__).resolve().parents[1]
OUT_FIXTURE = ROOT / "tests" / "fixtures" / "b07-story-packs.json"
OUT_DOC = ROOT / "docs" / "b07-story-packs.md"
DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))

# GDT / memory layout (real FS segment descriptor like G57)
GDT_BASE = 0x00010000
CODE_BASE = 0x00100000
FS_BASE = 0x00200000
STUB_BASE = 0x00300000
POOL_BASE = 0x00400000
STACK_BASE = 0x00500000
STACK_TOP = STACK_BASE + 0x00010000
RET_SENTINEL = STUB_BASE + 0x0F00

# Verified FS slot -> LE:1 address (from docs/fs-initialization-audit.md)
FS_TARGETS: dict[int, int] = {
    0x015: 0x98CC,
    0x01D: 0x81D9,
    0x045: 0xA758,
    0x04D: 0xAE3A,
    0x08D: 0xCA49,
    0x0DD: 0x90E9,
    0x0E1: 0x8227,
    0x0E9: 0x8273,
    0x0ED: 0x82C3,
    0x0F1: 0x839F,
    0x105: 0x878D,
    0x109: 0x9E41,
    0x14B: 0x11DDE,
    0x157: 0xD2D1,
    0x1A3: 0x11D2E,
}

# Ordered by number of maps where each B07 object appears (scenario-load-audit.md)
STORY_OBJECTS: list[dict[str, Any]] = [
    {
        "id": "chained-warrior",
        "name": "Закованный воин",
        "dat": "ARMY__01.DAT",
        "wrk": "ARMY__01.WRK",
        "template_index": 20,
        "entry": 0xF64,
        "end": 0xFD1,
        "record_size": 34,
        "maps": [2, 22],
        "slot_info": "слот 6 (Кочет), карты 02 и 22",
        "fs_slots": [0x015, 0x01D, 0x045],
        "fs_data": [0x10],
        "player_sees": "Анимированный пленник (кадры 0x907..0x911). При гибели (+19 ≤ 0 → FA) удаляется и спавнит освобождённого воина (шаблон 0x113, +31 = 8).",
        "port_status": "не загружается (слот 6 вне `settlement-actors`)",
    },
    {
        "id": "exit",
        "name": "Выход",
        "dat": "ARMY__00.DAT",
        "wrk": "ARMY__00.WRK",
        "template_index": 24,
        "entry": 0x3A9,
        "end": 0x3F0,
        "record_size": 43,
        "maps": [10],
        "slot_info": "слот 6 (Дракон), карта 10 (2 шт.: (1040,1232) и (592,592))",
        "fs_slots": [0x14B, 0x1A3],
        "fs_data": [0x10],
        "player_sees": "Точка выхода из пещеры дракона. Каждые 64 тика проверяет область 14×14 (`7..7`) вокруг себя; при живом юните игроков 0..2 (маска `7`) ставит `[1EC6] = 3` (победа кампании).",
        "port_status": "уже грузится в `SkirmishRockfall.cs:30` (не отмечен в старом списке G1)",
    },
    {
        "id": "prison",
        "name": "Тюрьма",
        "dat": "ARMY__01.DAT",
        "wrk": "ARMY__01.WRK",
        "template_index": 21,
        "entry": 0xFD1,
        "end": 0x102D,
        "record_size": 34,
        "maps": [6],
        "slot_info": "слот 6 (Гарик), карта 06",
        "fs_slots": [0x015, 0x01D, 0x045, 0x08D],
        "fs_data": [],
        "player_sees": "Клетка/тюрьма (кадр 0x912, HP = 20). При разрушении (+19 ≤ 0 → FA) удаляется и спавнит объект `0x113` с `+31 = 0x14`.",
        "port_status": "не загружается (слот 6 вне `settlement-actors`)",
    },
    {
        "id": "orb-of-sight",
        "name": "Шар прозрения",
        "dat": "ARMY__00.DAT",
        "wrk": "ARMY__00.WRK",
        "template_index": 28,
        "entry": 0x488,
        "end": 0x499,
        "record_size": 50,
        "maps": [5],
        "slot_info": "слот 6 (Магус), карта 05",
        "fs_slots": [0x015, 0x157],
        "fs_data": [0x08, 0x10],
        "player_sees": "Предмет на земле (`+31 = 0x10`, HP = 100), кадры 0x1BB..0x1BF (общий хвост `0x218`). Поднимается по `AH=8` (обнуляет `+31` и `+19`), при `HP ≤ 0 → FA` удаляется.",
        "port_status": "не загружается (нет загрузчика `ARMY__00 28`)",
    },
    {
        "id": "disease",
        "name": "Болезнь",
        "dat": "ARMY__00.DAT",
        "wrk": "ARMY__00.WRK",
        "template_index": 15,
        "entry": 0x29B,
        "end": 0x311,
        "record_size": 50,
        "maps": [4],
        "slot_info": "слот 6 (Мирон), карта 04",
        "fs_slots": [0x157],
        "fs_data": [0x08, 0x10],
        "player_sees": "Предмет на земле (`+31 = 0x13`, HP = 100), кадры 0x1C0..0x1C4. Поднимается по `AH=8` (обнуляет `+31` и `+19`).",
        "port_status": "не загружается (нет загрузчика `ARMY__00 15`)",
    },
    {
        "id": "phantom",
        "name": "Фантом",
        "dat": "ARMY__03.DAT",
        "wrk": "ARMY__03.WRK",
        "template_index": 3,
        "entry": 0x212,
        "end": 0x2B9,
        "record_size": 51,
        "maps": [1],
        "slot_info": "слот 0 (Олег), карта 01",
        "fs_slots": [0x01D, 0x04D, 0x0DD, 0x0E1, 0x0E9, 0x0ED, 0x0F1, 0x105, 0x109],
        "fs_data": [],
        "player_sees": "Призванный дух (`+20=FF`, `+31=7F` таймер жизни, `+32=FF`, `+0F=7`, `+14=D8`). Живёт, пока `+31 > 0`, теряя заряд по случайному биту `+2E & 7 == 0`, затем обнуляет HP.",
        "port_status": "не загружается в стартовом сценарии (`ARMY__03 3` отсутствует в загрузчиках)",
    },
]


def _gdt_entry(base: int, limit: int, access: int, gran: int = 0xCF) -> bytes:
    return struct.pack(
        "<HHBBBB",
        limit & 0xFFFF,
        base & 0xFFFF,
        (base >> 16) & 0xFF,
        access,
        (gran & 0xF0) | ((limit >> 16) & 0x0F),
        (base >> 24) & 0xFF,
    )


def _lookup_annotation(addr: int, regions: list[dict[str, Any]]) -> str:
    hits = [
        f"`{r['id']}` ({r['status']})"
        for r in regions
        if r.get("module") == "LE:1" and int(r.get("start", -1)) <= addr < int(r.get("end", -1))
    ]
    return hits[0] if hits else "не размечено"


def _make_cases(obj_id: str) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    if obj_id == "chained-warrior":
        cases.append({"ah": 0, "tick": 0, "flags14": 0, "hp": 20, "frame": 0x907, "spawn_ok": True, "label": "init"})
        for i in range(49):
            hp = 20 if i < 20 else (0 if i < 32 else (-2 if i < 40 else -5))
            frame = 0x907 + (i % 12)
            flags14 = 0x80 if i % 5 == 0 else 0
            cases.append({"ah": 1, "tick": i, "flags14": flags14, "hp": hp, "frame": frame, "spawn_ok": i % 2 == 0, "label": f"t{i}"})
    elif obj_id == "prison":
        cases.append({"ah": 0, "tick": 0, "flags14": 0, "hp": 20, "frame": 0x912, "spawn_ok": True, "label": "init"})
        for i in range(49):
            hp = 20 if i < 18 else (0 if i < 30 else (-1 if i < 38 else -5))
            flags14 = 0x80 if i % 4 == 0 else 0
            cases.append({"ah": 1, "tick": i, "flags14": flags14, "hp": hp, "frame": 0x912, "spawn_ok": i % 3 != 0, "label": f"t{i}"})
    elif obj_id == "exit":
        cases.append({"ah": 0, "tick": 0, "flags14": 0, "hp": 1, "frame": 0, "found": False, "x": 1040, "y": 1232, "label": "init"})
        for i in range(49):
            tick = 0 if i % 3 == 0 else (i & 0x3F)
            found = (i % 2 == 0)
            cases.append({"ah": 1, "tick": tick, "flags14": 0, "hp": 1, "frame": 0, "found": found, "x": 592 + i * 8, "y": 592 + i * 4, "label": f"t{i}"})
    elif obj_id == "orb-of-sight":
        cases.append({"ah": 0, "tick": 0, "flags14": 0, "hp": 100, "frame": 0x1BB, "probe": 0, "label": "init"})
        cases.append({"ah": 8, "tick": 0, "flags14": 0, "hp": 100, "frame": 0x1BB, "item": 0x10, "probe": 0, "label": "pickup"})
        for i in range(48):
            hp = 100 if i < 30 else (0 if i < 40 else -5)
            frame = 0x1BB + (i % 5)
            tick = 0 if i % 8 == 0 else i
            flags14 = 0x80 if i % 6 == 0 else 0
            probe = 0 if i % 3 != 0 else 1
            cases.append({"ah": 1, "tick": tick, "flags14": flags14, "hp": hp, "frame": frame, "item": 0x10, "probe": probe, "label": f"t{i}"})
    elif obj_id == "disease":
        cases.append({"ah": 0, "tick": 0, "flags14": 0, "hp": 100, "frame": 0x1C0, "probe": 0, "label": "init"})
        cases.append({"ah": 8, "tick": 0, "flags14": 0, "hp": 100, "frame": 0x1C0, "item": 0x13, "probe": 0, "label": "pickup"})
        for i in range(48):
            hp = 100 if i < 30 else (0 if i < 40 else -5)
            frame = 0x1C0 + (i % 5)
            tick = i
            flags14 = 0x80 if i % 5 == 0 else 0
            probe = 0 if i % 3 != 0 else 1
            cases.append({"ah": 1, "tick": tick, "flags14": flags14, "hp": hp, "frame": frame, "item": 0x13, "probe": probe, "label": f"t{i}"})
    elif obj_id == "phantom":
        cases.append({"ah": 0, "tick": 0, "flags14": 0, "hp": 60, "frame": 4, "rand": 0x12, "life": 0, "label": "init"})
        for i in range(49):
            life = 0 if i < 6 else (i % 10)
            hp = 60 if i < 38 else 0
            flags14 = 0x80 if i % 4 == 0 else 0
            rand = (i * 3) & 0xFF
            cases.append({"ah": 1, "tick": i, "flags14": flags14, "hp": hp, "frame": 4, "rand": rand, "life": life, "label": f"t{i}"})
    else:
        raise ValueError(obj_id)
    assert len(cases) == 50, (obj_id, len(cases))
    return cases


def _run_case_unicorn(
    wrk_bytes: bytes,
    obj: dict[str, Any],
    case: dict[str, Any],
) -> dict[str, Any]:
    mu = Uc(UC_ARCH_X86, UC_MODE_32)
    mu.mem_map(GDT_BASE, 0x1000)
    mu.mem_map(CODE_BASE, 0x10000)
    mu.mem_map(FS_BASE, 0x1000)
    mu.mem_map(STUB_BASE, 0x2000)
    mu.mem_map(POOL_BASE, 0x2000)
    mu.mem_map(STACK_BASE, 0x10000)

    # Real GDT: 0x08 code, 0x10 data, 0x18 FS -> FS_BASE
    gdt = (
        _gdt_entry(0, 0, 0, 0)
        + _gdt_entry(0, 0xFFFFF, 0x9A)
        + _gdt_entry(0, 0xFFFFF, 0x92)
        + _gdt_entry(FS_BASE, 0xFFF, 0x92, 0x40)
    )
    mu.mem_write(GDT_BASE, gdt)
    mu.reg_write(UC_X86_REG_GDTR, (0, GDT_BASE, len(gdt) - 1, 0))
    mu.reg_write(UC_X86_REG_CS, 0x08)
    mu.reg_write(UC_X86_REG_DS, 0x10)
    mu.reg_write(UC_X86_REG_ES, 0x10)
    mu.reg_write(UC_X86_REG_SS, 0x10)
    mu.reg_write(UC_X86_REG_FS, 0x18)

    mu.mem_write(CODE_BASE, wrk_bytes)
    mu.mem_write(RET_SENTINEL, b"\x90\xf4")  # nop; hlt

    # Write FS data fields & stub pointers
    mu.mem_write(FS_BASE + 0x08, struct.pack("<I", POOL_BASE))
    mu.mem_write(FS_BASE + 0x10, struct.pack("<I", case.get("tick", 0)))
    stub_to_slot: dict[int, int] = {}
    for slot in FS_TARGETS:
        stub_addr = STUB_BASE + slot
        stub_to_slot[stub_addr] = slot
        mu.mem_write(FS_BASE + slot, struct.pack("<I", stub_addr))
        mu.mem_write(stub_addr, b"\xc3")  # ret

    # Object record at POOL_BASE + 0x100, spawned object slot at POOL_BASE + 0x200
    obj_ptr = POOL_BASE + 0x100
    spawn_ptr = POOL_BASE + 0x200
    rec = bytearray(max(obj["record_size"], 0x40))
    rec[0] = 1
    struct.pack_into("<H", rec, 1, case.get("frame", 0) & 0xFFFF)
    rec[3] = 6 if obj["id"] != "phantom" else 0
    struct.pack_into("<I", rec, 4, case.get("x", 0x400))
    struct.pack_into("<I", rec, 8, case.get("y", 0x400))
    rec[0x0E] = obj["template_index"]
    rec[0x14] = case.get("flags14", 0)
    rec[0x19] = case.get("hp", 0) & 0xFF
    rec[0x2E] = case.get("rand", 0) & 0xFF
    rec[0x31] = case.get("life", case.get("item", 0)) & 0xFF
    mu.mem_write(obj_ptr, bytes(rec))

    # Stack return to sentinel
    mu.reg_write(UC_X86_REG_ESP, STACK_TOP - 4)
    mu.mem_write(STACK_TOP - 4, struct.pack("<I", RET_SENTINEL))

    ah = case["ah"]
    mu.reg_write(UC_X86_REG_EAX, (ah << 8))
    mu.reg_write(UC_X86_REG_EBX, 0)
    mu.reg_write(UC_X86_REG_ESI, obj_ptr)
    mu.reg_write(UC_X86_REG_EDI, obj_ptr)

    calls: list[dict[str, int]] = []
    # Keep exit/orb/disease/phantom fast & deterministic
    def on_code(uc: Uc, address: int, _size: int, _user: Any) -> None:
        if address in stub_to_slot:
            slot = stub_to_slot[address]
            eax = uc.reg_read(UC_X86_REG_EAX)
            ebx = uc.reg_read(UC_X86_REG_EBX)
            ecx = uc.reg_read(UC_X86_REG_ECX)
            edx = uc.reg_read(UC_X86_REG_EDX)
            calls.append({"slot": slot, "eax": eax, "ebx": ebx, "ecx": ecx, "edx": edx})
            ef = uc.reg_read(UC_X86_REG_EFLAGS)
            if slot == 0x045:
                if case.get("spawn_ok", True):
                    uc.reg_write(UC_X86_REG_EDI, spawn_ptr)
                    uc.reg_write(UC_X86_REG_EFLAGS, ef | 0x40)  # ZF=1 success
                else:
                    uc.reg_write(UC_X86_REG_EFLAGS, ef & ~0x40)  # ZF=0 fail
            elif slot == 0x14B:
                uc.reg_write(UC_X86_REG_EAX, 1 if case.get("found", False) else 0)
            elif slot == 0x157:
                uc.reg_write(UC_X86_REG_EAX, case.get("probe", 0))
            elif slot == 0x109:
                uc.reg_write(UC_X86_REG_EAX, case.get("rand", 0))
            elif slot == 0x0E1:
                # 8227 uses an inline 24-byte table immediately after call fs:[0xe1]
                esp = uc.reg_read(UC_X86_REG_ESP)
                ret_addr = struct.unpack("<I", uc.mem_read(esp, 4))[0]
                uc.mem_write(esp, struct.pack("<I", ret_addr + 0x18))
            elif slot == 0x1A3:
                pass
        elif address == RET_SENTINEL:
            uc.emu_stop()

    mu.hook_add(UC_HOOK_CODE, on_code, begin=STUB_BASE, end=STUB_BASE + 0x1000)
    mu.emu_start(CODE_BASE + obj["entry"], RET_SENTINEL, count=500)

    out_rec = bytes(mu.mem_read(obj_ptr, obj["record_size"]))
    out_spawn = bytes(mu.mem_read(spawn_ptr, max(obj["record_size"], 0x38)))
    return {
        "label": case["label"],
        "ah": ah,
        "rec_hex": out_rec.hex(),
        "spawn_31": out_spawn[0x31],
        "calls": calls,
        "eax": mu.reg_read(UC_X86_REG_EAX),
    }


def build_payload(game_dir: Path = DEFAULT_GAME, wrk_override: dict[str, bytes] | None = None) -> dict[str, Any]:
    ann = json.loads((ROOT / "data" / "reverse_engineering" / "annotations.json").read_text(encoding="utf-8"))["regions"]
    packs: list[dict[str, Any]] = []
    for obj in STORY_OBJECTS:
        wrk_bytes = wrk_override[obj["wrk"]] if wrk_override and obj["wrk"] in wrk_override else (game_dir / obj["wrk"]).read_bytes()
        cases = _make_cases(obj["id"])
        results = [_run_case_unicorn(wrk_bytes, obj, c) for c in cases]
        digest = hashlib.sha256(json.dumps(results, sort_keys=True).encode("utf-8")).hexdigest()
        fs_info = [
            {
                "slot": f"0x{s:03X}",
                "le1": f"0x{FS_TARGETS[s]:04X}",
                "annotation": _lookup_annotation(FS_TARGETS[s], ann),
            }
            for s in obj["fs_slots"]
        ]
        packs.append(
            {
                "id": obj["id"],
                "name": obj["name"],
                "dat": obj["dat"],
                "wrk": obj["wrk"],
                "template_index": obj["template_index"],
                "entry": f"0x{obj['entry']:X}",
                "end": f"0x{obj['end']:X}",
                "record_size": obj["record_size"],
                "maps": obj["maps"],
                "slot_info": obj["slot_info"],
                "fs_info": fs_info,
                "fs_data": [f"0x{d:02X}" for d in obj["fs_data"]],
                "player_sees": obj["player_sees"],
                "port_status": obj["port_status"],
                "case_count": len(results),
                "cases_sha256": digest,
                "cases": results,
            }
        )
    return {"format_version": 1, "total_cases": sum(p["case_count"] for p in packs), "packs": packs}


def render_doc(payload: dict[str, Any]) -> str:
    lines = [
        "# Сюжетные объекты B07: пакеты подключения (G68)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/b07_story_packs.py --write`.",
        "Фикстура: `tests/fixtures/b07-story-packs.json` (**" + str(payload["total_cases"]) + "** реальных Unicorn-случаев: по **50** на каждый из 6 шаблонов из [scenario-load-audit.md](scenario-load-audit.md)).",
        "",
        "Порядок — по числу карт, где объект встречается.",
        "",
        "## Сводка пакетов",
        "",
        "| # | Объект | Шаблон | Карты | WRK-вход | Службы `FS` | Случаев Unicorn | SHA-256 | Статус в порте |",
        "| ---: | --- | --- | --- | --- | --- | ---: | --- | --- |",
    ]
    for i, p in enumerate(payload["packs"], 1):
        fs_list = ", ".join(f"`{x['slot']}`→`{x['le1']}`" for x in p["fs_info"])
        lines.append(
            f"| {i} | **{p['name']}** | `{p['dat']}:{p['template_index']}` | `{p['maps']}` | `{p['wrk']} {p['entry']}..{p['end']}` | {fs_list} | {p['case_count']} | `{p['cases_sha256'][:12]}` | {p['port_status']} |"
        )

    for p in payload["packs"]:
        lines.extend(
            [
                "",
                f"## {p['name']} (`{p['dat']}:{p['template_index']}`)",
                "",
                f"- **Где стоит:** {p['slot_info']}.",
                f"- **Скрипт WRK:** `{p['wrk']}` `{p['entry']}..{p['end']}` (размер записи `{p['record_size']}` Б).",
                f"- **Что видит игрок:** {p['player_sees']}",
                f"- **Поля данных `FS`:** `{', '.join(p['fs_data']) or 'нет'}`.",
                f"- **Случаи Unicorn:** `{p['case_count']}`, SHA-256: `{p['cases_sha256']}`.",
                "",
                "| Слот `FS` | Адрес `LE:1` | Статус в `annotations.json` |",
                "| --- | --- | --- |",
            ]
        )
        for x in p["fs_info"]:
            lines.append(f"| `{x['slot']}` | `{x['le1']}` | {x['annotation']} |")

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Закованный воин (`ARMY__01:20`, карты 2 и 22) и Тюрьма (`ARMY__01:21`, карта 6)** — добавить загрузчик/обработчик в `scripts/SkirmishHorde.cs` (или `SkirmishScenery.cs`) для слота 6 с проверкой по фикстуре `tests/fixtures/b07-story-packs.json`. Проверить: `scenario_load_audit.py --check`.",
            "2. **Шар прозрения (`ARMY__00:28`, карта 5) и Болезнь (`ARMY__00:15`, карта 4)** — подключить как поднимаемые предметы (`AH=0/1/8`, `FS:157` и `FS:015`). Проверить: тест подбора и обновления по фикстуре G68.",
            "3. **Фантом (`ARMY__03:3`, карта 1)** — загружать начального фантома слота 0 (привязка к `SpawnPhantom` / встроенной таблице `0x267..0x27E` после `FS:0E1`). Проверить: тест на карте 1.",
            "4. **Выход (`ARMY__00:24`, карта 10)** — уже грузится в `SkirmishRockfall.cs:30`; при необходимости отметить его в `tools/scenario_load_audit.py`, чтобы G1 показывал актуальные 6 → 5 незагруженных записей.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/check G68 B07 story object Unicorn packs.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    args = parser.parse_args(argv)

    payload = build_payload(args.game)
    doc = render_doc(payload)
    fx_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    if args.write:
        OUT_FIXTURE.write_text(fx_text, encoding="utf-8")
        OUT_DOC.write_text(doc, encoding="utf-8")
        print(f"wrote {OUT_FIXTURE.relative_to(ROOT)} ({payload['total_cases']} cases) and {OUT_DOC.relative_to(ROOT)}")
        return 0

    ok = True
    if not OUT_FIXTURE.exists() or OUT_FIXTURE.read_text(encoding="utf-8") != fx_text:
        print(f"{OUT_FIXTURE.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != doc:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if ok:
        print(f"G68 fixture and doc are up to date ({payload['total_cases']} cases)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
