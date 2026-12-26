#!/usr/bin/env python3
"""G135: discover every EDD5 call in NORWIND.EXE (LE:1, 31 calls) and all ARMY__0N.WRK
(79 calls in ARMY__03.WRK via FS:143 -> EE38 -> EDD5), plus EF3F reaction tables
(DDBh, E23h, E6Bh, EB3h), and determine every (AL, AH, BL) strictly by live Unicorn execution."""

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

from unicorn import UC_HOOK_CODE, Uc
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDI,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_EIP,
    UC_X86_REG_EBP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, analyze, read_le_objects  # noqa: E402
from forestry_source import source_constants  # noqa: E402
from verify_campaign_marks import BASE, machine  # noqa: E402
import verify_hermit as vh  # noqa: E402

OUT_FIXTURE = ROOT / "tests" / "fixtures" / "message-senders.json"
OUT_DOC = ROOT / "docs" / "message-senders.md"

RET_SENTINEL = 0x1F0000
EDD5_ADDR = BASE + 0xEDD5


def game_dir_from_env() -> Path | None:
    val = os.environ.get("NORTHWIND_GAME", "").strip()
    if not val:
        return None
    p = Path(val)
    return p if (p / "NORWIND.EXE").exists() else None


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_diplomacy_catalog(root: Path = ROOT) -> dict[int, dict[str, Any]]:
    data = json.loads((root / "data" / "original_diplomacy.json").read_text(encoding="utf-8"))
    out: dict[int, dict[str, Any]] = {}
    for entry in data["types"]:
        raw_text = entry.get("text", "")
        text = raw_text.split("\xa0")[0].replace("\x01", "").replace("\r", " / ").strip()
        out[int(entry["type"])] = {
            "type": int(entry["type"]),
            "handler": int(entry["handler"]),
            "handler_hex": f"0x{int(entry['handler']):04X}",
            "text": text,
        }
    return out


def scan_binary_call_sites(game_dir: Path) -> dict[str, Any]:
    exe_path = game_dir / "NORWIND.EXE"
    raw = exe_path.read_bytes()
    _, objs = read_le_objects(raw, INNER_MZ)
    le1 = bytes(objs[0]["payload"])

    le1_calls: list[int] = []
    for i in range(len(le1) - 5):
        if le1[i] in (0xE8, 0xE9):
            rel = struct.unpack_from("<i", le1, i + 1)[0]
            if i + 5 + rel == 0xEDD5:
                le1_calls.append(i)

    wrk_calls: dict[str, list[int]] = {}
    for n in range(6):
        wp = game_dir / f"ARMY__{n:02d}.WRK"
        if not wp.exists():
            continue
        wb = wp.read_bytes()
        pos = 0
        hits: list[int] = []
        while True:
            k = wb.find(b"\x64\x67\xff\x16\x43\x01", pos)
            if k == -1:
                break
            hits.append(k)
            pos = k + 1
        if hits:
            wrk_calls[wp.name] = hits

    return {
        "exe_sha256": sha256_file(exe_path),
        "army03_wrk_sha256": sha256_file(game_dir / "ARMY__03.WRK"),
        "le1_calls": le1_calls,
        "wrk_calls": wrk_calls,
    }


def _make_le1_uc(
    game_dir: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
    le3_patches: list[tuple[int, bytes]] | None = None,
) -> Uc:
    exe_bytes = (game_dir / "NORWIND.EXE").read_bytes()
    _, objs = read_le_objects(exe_bytes, INNER_MZ)
    le3 = bytes(objs[2]["payload"])
    mu = machine(game_dir)
    # Map LE:3 data at 0x0000 (where NORWIND.EXE keeps DS globals like DDBh, E23h, etc.)
    mu.mem_write(0, le3)
    mu.mem_map(0x1F0000, 0x1000)
    mu.mem_write(RET_SENTINEL, b"\x90" * 16)
    mu.mem_map(0x280000, 0x80000)
    for addr, data in (le1_patches or []):
        mu.mem_write(BASE + addr, data)
    for addr, data in (le3_patches or []):
        mu.mem_write(addr, data)
    esp = 0x80000
    mu.reg_write(UC_X86_REG_ESP, esp)
    mu.mem_write(esp, struct.pack("<I", RET_SENTINEL))
    return mu


def _exec_le1_capture_edd5(
    mu: Uc,
    start_rva: int,
    stop_rvas: set[int],
    stubs: dict[int, Any] | None = None,
    max_steps: int = 20000,
) -> list[dict[str, int]]:
    """Run LE:1 code from start_rva, intercepting 0xEDD5 and recording (call_site, AL, AH, BL)."""
    captured: list[dict[str, int]] = []
    stub_abs = {BASE + rva: fn for rva, fn in (stubs or {}).items()}
    stop_abs = {RET_SENTINEL} | {BASE + rva for rva in stop_rvas}
    stopped = [False]

    def on_code(uc: Uc, addr: int, size: int, _u: Any) -> None:
        if addr in stop_abs:
            stopped[0] = True
            uc.emu_stop()
            return
        if addr == EDD5_ADDR:
            esp = uc.reg_read(UC_X86_REG_ESP)
            ret = struct.unpack("<I", uc.mem_read(esp, 4))[0]
            call_site = ret - BASE - 5
            eax = uc.reg_read(UC_X86_REG_EAX)
            ebx = uc.reg_read(UC_X86_REG_EBX)
            captured.append(
                {
                    "call_site": call_site,
                    "al": eax & 0xFF,
                    "ah": (eax >> 8) & 0xFF,
                    "bl": ebx & 0xFF,
                    "bh": (ebx >> 8) & 0xFF,
                }
            )
            uc.reg_write(UC_X86_REG_ESP, esp + 4)
            uc.reg_write(UC_X86_REG_EIP, ret)
            return
        if addr in stub_abs:
            fn = stub_abs[addr]
            if fn is not None:
                fn(uc)
            esp = uc.reg_read(UC_X86_REG_ESP)
            ret = struct.unpack("<I", uc.mem_read(esp, 4))[0]
            uc.reg_write(UC_X86_REG_ESP, esp + 4)
            uc.reg_write(UC_X86_REG_EIP, ret)

    h = mu.hook_add(UC_HOOK_CODE, on_code)
    try:
        mu.emu_start(BASE + start_rva, RET_SENTINEL, count=max_steps)
    finally:
        mu.hook_del(h)
    if not stopped[0] and mu.reg_read(UC_X86_REG_EIP) not in stop_abs:
        raise RuntimeError(f"LE1 run from 0x{start_rva:X} did not stop cleanly (eip=0x{mu.reg_read(UC_X86_REG_EIP) - BASE:X})")
    return captured


# Metadata for all 31 LE:1 EDD5 callers (port symbols verified programmatically against scripts/*.cs)
LE1_META: dict[int, dict[str, Any]] = {
    0x44F4: {
        "proc": "44C0",
        "condition": "Предводитель игрока ([1974]) погиб (+19 <= 0)",
        "port_symbol": "Skirmish.CheckLeader",
        "port_file": "scripts/SkirmishMessages.cs",
        "autonomous_war": False,
    },
    0x4F26: {
        "proc": "4E40",
        "condition": "1-й приказ атаки по мирному объекту ([0D]&3 == 2, [L3+0E] != цель)",
        "port_symbol": "OriginalPointerCommands.AttackOrder",
        "port_file": "scripts/OriginalPointerCommands.cs",
        "autonomous_war": False,
    },
    0x4F3B: {
        "proc": "4E40",
        "condition": "2-й приказ атаки по тому же мирному объекту ([L3+0E] == цель)",
        "port_symbol": "Skirmish.DeclareWarByOrder",
        "port_file": "scripts/Skirmish.cs",
        "autonomous_war": False,
    },
    0xD997: {
        "proc": "D895",
        "condition": "Встреча с неизвестным народом (отношение +B9 == 0 в зоне обзора)",
        "port_symbol": "Skirmish.Contact",
        "port_file": "scripts/Skirmish.cs",
        "autonomous_war": False,
    },
    0xED7D: {
        "proc": "ED64",
        "condition": "Игрок выбрал строку в окне дипломатии (тип [esi+1A] к [esi+1B])",
        "port_symbol": "Skirmish.SendMessage",
        "port_file": "scripts/SkirmishMessages.cs",
        "autonomous_war": False,
    },
    0xEDBF: {
        "proc": "ED93",
        "condition": "Игрок выбрал ответ в окне дипломатии (тип [esi+1A] к [esi+1B])",
        "port_symbol": "Skirmish.SendMessage",
        "port_file": "scripts/SkirmishMessages.cs",
        "autonomous_war": False,
    },
    0xEE40: {
        "proc": "EE38 (FS:143)",
        "condition": "Мост FS:143 для всех 79 вызовов скриптов отшельников и магии в ARMY__03.WRK",
        "port_symbol": "SkirmishRufinWorld.Say",
        "port_file": "scripts/SkirmishRufin.cs",
        "autonomous_war": False,
    },
    0xEFA7: {
        "proc": "EF3F",
        "condition": "Реакция 3-й стороны к отправителю BL по таблице [EBP] (DDBh/E23h/E6Bh/EB3h)",
        "port_symbol": "OriginalDiplomacyRules.ReactAt",
        "port_file": "scripts/OriginalDiplomacyRules.cs",
        "autonomous_war": True,
    },
    0xEFB7: {
        "proc": "EF3F",
        "condition": "Реакция 3-й стороны к получателю BH по таблице [EBP] (DDBh/E23h/E6Bh/EB3h)",
        "port_symbol": "OriginalDiplomacyRules.ReactAt",
        "port_file": "scripts/OriginalDiplomacyRules.cs",
        "autonomous_war": True,
    },
    0xF285: {
        "proc": "F250",
        "condition": "Зеркальное знакомство: получатель 03h отвечает тем же 03h инициатору",
        "port_symbol": "OriginalDiplomacyRules.Handle",
        "port_file": "scripts/OriginalDiplomacyRules.cs",
        "autonomous_war": False,
    },
    0xF38E: {
        "proc": "F358",
        "condition": "Игрок предъявил предмет 09h (чужой посох отшельника) в диалоге",
        "port_symbol": "OriginalQuestRules.GiveAndAnswer",
        "port_file": "scripts/OriginalQuest.cs",
        "autonomous_war": False,
    },
    0xF3CB: {
        "proc": "F395",
        "condition": "Игрок предъявил предмет 0Bh (чужой посох отшельника) в диалоге",
        "port_symbol": "OriginalQuestRules.GiveAndAnswer",
        "port_file": "scripts/OriginalQuest.cs",
        "autonomous_war": False,
    },
    0xF408: {
        "proc": "F3D2",
        "condition": "Игрок предъявил предмет 0Ah (чужой посох отшельника) в диалоге",
        "port_symbol": "OriginalQuestRules.GiveAndAnswer",
        "port_file": "scripts/OriginalQuest.cs",
        "autonomous_war": False,
    },
    0xF57F: {
        "proc": "F550",
        "condition": "Ответ отшельника о синем кристалле ([439A]==0602h -> 7Eh у Кочета, иначе 7Fh)",
        "port_symbol": "OriginalQuestRules.Run",
        "port_file": "scripts/OriginalQuest.cs",
        "autonomous_war": False,
    },
    0xF8AE: {
        "proc": "F862",
        "condition": "Щелчок по уведомлению «Обнаружен неизвестный народ!» → приветствие 95h",
        "port_symbol": "OriginalUnitActions.FF862",
        "port_file": "scripts/OriginalUnitActions.cs",
        "autonomous_war": False,
    },
    0x11886: {
        "proc": "117C5 (из 1188F)",
        "condition": "Мятеж/предательство (D3E5 → 1188F): счётчик [ai+73] > 2710h и (9E41&3Fh)==0",
        "port_symbol": "OriginalUnitActions.F117C5 (не подключено в Skirmish)",
        "port_file": "scripts/OriginalUnitActions.cs",
        "autonomous_war": True,
    },
    0x12121: {
        "proc": "120F0",
        "condition": "Применение предмета (синий камень / свиток 10 бессмертных воинов)",
        "port_symbol": "OriginalItemRules.Use",
        "port_file": "scripts/OriginalItems.cs",
        "autonomous_war": False,
    },
    0x21EC6: {
        "proc": "21E99",
        "condition": "Сбор налога и выплата жалования ИИ каждые 8192 такта ((turn & 1FFFh) == 0)",
        "port_symbol": "OriginalAiEconomy.Plan",
        "port_file": "scripts/OriginalAiSquads.cs",
        "autonomous_war": False,
    },
    0x2337A: {
        "proc": "2323A",
        "condition": "Поселение ИИ погибло ([ai+5]=1 при +19F1 > 0): разрывает отношения со всеми знакомыми",
        "port_symbol": "OriginalAiTurn.Collapse",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": True,
    },
    0x234D0: {
        "proc": "2323A",
        "condition": "Вассал ИИ набрал силу ([ai+19F1] > [ai+35]): отказывается платить дань",
        "port_symbol": "OriginalAiTurn.Decide",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x23533: {
        "proc": "2323A",
        "condition": "ИИ (свободный, [ai+1A27]&2 == 0) оценивает угрозу > порога → объявляет войну сам",
        "port_symbol": "OriginalAiTurn.Decide",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": True,
    },
    0x2376E: {
        "proc": "23667",
        "condition": "Исполнитель планов ИИ (план атаки, rel != 2) → объявляет войну перед походом",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": True,
    },
    0x237CF: {
        "proc": "23667",
        "condition": "ИИ получил предложение сдачи (00h) и отклоняет его («Мне нужна твоя жизнь!»)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x237F3: {
        "proc": "23667",
        "condition": "ИИ получил предложение союза (06h) и отклоняет его («Смерть сделает тебя лучше»)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x23854: {
        "proc": "23667",
        "condition": "ИИ переходит к угрозе в плане войны (04h «Ты еще пожалеешь...»)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x2388D: {
        "proc": "23667",
        "condition": "ИИ принимает капитуляцию (00h → ответ 01h, назначение дани)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x238C2: {
        "proc": "23667",
        "condition": "ИИ принимает предложение союза (06h → ответ 07h «Согласен»)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x2395B: {
        "proc": "23667",
        "condition": "ИИ сам предлагает союз (06h)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x23990: {
        "proc": "23667",
        "condition": "ИИ принимает предложение союза в мирной ветке (06h → 07h)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x239BA: {
        "proc": "23667",
        "condition": "ИИ принимает капитуляцию в мирной ветке (00h → 01h)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
    0x23A29: {
        "proc": "23667",
        "condition": "Слабый ИИ сам предлагает капитуляцию (00h)",
        "port_symbol": "OriginalAiPlans.Execute",
        "port_file": "scripts/OriginalAiRules.cs",
        "autonomous_war": False,
    },
}


def execute_all_le1_senders(
    game_dir: Path,
    le1_patches: list[tuple[int, bytes]] | None = None,
    le3_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    """Execute EVERY ONE of the 31 LE:1 EDD5 call sites in live Unicorn."""
    by_site: dict[int, list[dict[str, int]]] = {}

    def record(caps: list[dict[str, int]]) -> None:
        for c in caps:
            by_site.setdefault(c["call_site"], []).append(c)

    # 1. 0x44F4 (via 44C0)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x1EC6, b"\x00")
    mu.mem_write(0x1972, b"\x00")
    mu.mem_write(0x1974, struct.pack("<I", 0x290000))
    mu.mem_write(0x1CAD, struct.pack("<i", -1))
    mu.mem_write(0x290000, bytes(0x40))  # +19 == 0 (dead)
    record(_exec_le1_capture_edd5(mu, 0x44C0, {0x4543}, {0xA320: None}))

    # 2 & 3. 0x4F26 and 0x4F3B (via 4F04..4F40 in 4E40)
    for confirmed in (False, True):
        mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
        mu.mem_write(0x1972, b"\x00")
        target = 0x290100
        rec = bytearray(0x40)
        rec[3] = 6  # peaceful owner 6
        mu.mem_write(target, bytes(rec))
        mu.mem_write(0x0E, struct.pack("<I", target if confirmed else 0))
        mu.reg_write(UC_X86_REG_ESI, target)

        def stub_ee69_miss(uc: Uc) -> None:
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) | 0x40)

        record(_exec_le1_capture_edd5(mu, 0x4F04, {0x4F40, 0x4FB2}, {0xEE69: stub_ee69_miss}))

    # 4. 0xD997 (inside D895)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    rec = bytearray(0x40)
    rec[3] = 0
    mu.mem_write(0x290000, bytes(rec))
    mu.reg_write(UC_X86_REG_ESI, 0x290000)
    mu.reg_write(UC_X86_REG_EBX, 3)
    mu.reg_write(UC_X86_REG_ECX, 3)
    mu.reg_write(UC_X86_REG_EBP, 0)
    record(_exec_le1_capture_edd5(mu, 0xD989, {0xDA21}))

    # 5. 0xED7D (via ED64)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x1972, b"\x00")
    w = bytearray(0x30)
    w[0x1A] = 0x05  # dynamic message type from menu widget
    w[0x1B] = 0x03  # target participant
    mu.mem_write(0x290000, bytes(w))
    mu.reg_write(UC_X86_REG_ESI, 0x290000)

    def set_zf1(uc: Uc) -> None:
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) | 0x40)

    def set_zf0(uc: Uc) -> None:
        uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~0x40)

    record(_exec_le1_capture_edd5(mu, 0xED64, {0xED83, 0xED92}, {0xE5AB: set_zf1}))

    # 6. 0xEDBF (via ED93..EDC5)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x1972, b"\x00")
    w = bytearray(0x30)
    w[0x1A] = 0x07  # dynamic answer type from menu widget
    w[0x1B] = 0x03
    mu.mem_write(0x290000, bytes(w))
    mu.reg_write(UC_X86_REG_ESI, 0x290000)

    def stub_ee49(uc: Uc) -> None:
        uc.reg_write(UC_X86_REG_EDI, 0x290200)

    record(_exec_le1_capture_edd5(mu, 0xEDA5, {0xEDC5}, {0xEE49: stub_ee49}))

    # 7. 0xEE40 (via EE38 = FS:143 bridge)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    rec = bytearray(0x40)
    rec[3] = 6
    mu.mem_write(0x290000, bytes(rec))
    mu.reg_write(UC_X86_REG_ESI, 0x290000)
    mu.reg_write(UC_X86_REG_EAX, 0x59)
    mu.reg_write(UC_X86_REG_EDX, 0)
    record(_exec_le1_capture_edd5(mu, 0xEE38, set()))

    # 8 & 9. 0xEFA7 and 0xEFB7 (via EF3F with real DDBh table)
    for rel_bh, rel_bl in ((3, 0), (0, 3)):
        mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
        mu.mem_write(0xDD7, struct.pack("<I", 0))
        mu.mem_write(0x6C6, b"\x04")
        mu.mem_write(0x6BA, struct.pack("<I", 0x280000))
        # Third party d=2: relations to bl=0 and bh=1
        mu.mem_write(0x97A + 2 * 0xF5 + 0xB9 + 0, bytes([rel_bl]))
        mu.mem_write(0x97A + 2 * 0xF5 + 0xB9 + 1, bytes([rel_bh]))
        mu.reg_write(UC_X86_REG_EBX, (1 << 8) | 0)  # bl=0, bh=1
        mu.reg_write(UC_X86_REG_EBP, 0xDDB)
        record(_exec_le1_capture_edd5(mu, 0xEF3F, set()))

    # 10. 0xF285 (via F276 inside F250)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x29000A, struct.pack("<H", 0x0506))
    mu.reg_write(UC_X86_REG_EDI, 0x290000)
    mu.reg_write(UC_X86_REG_EBX, (3 << 8) | 0)
    mu.reg_write(UC_X86_REG_EDX, 0)
    record(_exec_le1_capture_edd5(mu, 0xF276, set()))

    # 11, 12, 13. 0xF38E, 0xF3CB, 0xF408 (via F37C, F3B9, F3F6)
    for entry in (0xF37C, 0xF3B9, 0xF3F6):
        mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
        esp = mu.reg_read(UC_X86_REG_ESP) - 4
        mu.reg_write(UC_X86_REG_ESP, esp)
        mu.mem_write(esp, struct.pack("<I", 0))  # [esp] = speaker player 0
        mu.mem_write(0x290009, b"\x06")  # [edi+9] = hermit 6
        mu.reg_write(UC_X86_REG_EDI, 0x290000)
        record(_exec_le1_capture_edd5(mu, entry, set(), {0x1243A: None}))

    # 14. 0xF57F (via F56A twice: [439A]=0602h -> 7Eh, else -> 7Fh)
    for crystal_place in (0x0602, 0x0101):
        mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
        esp = mu.reg_read(UC_X86_REG_ESP) - 4
        mu.reg_write(UC_X86_REG_ESP, esp)
        mu.mem_write(esp, struct.pack("<I", 0))
        mu.mem_write(0x439A, struct.pack("<H", crystal_place))
        mu.mem_write(0x290009, b"\x06")
        mu.reg_write(UC_X86_REG_EDI, 0x290000)
        record(_exec_le1_capture_edd5(mu, 0xF56A, {0xF584}))

    # 15. 0xF8AE (via F89B inside F862)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x1972, b"\x00")
    mu.mem_write(0x29000A, struct.pack("<I", (3 << 16) | 0x0506))
    mu.reg_write(UC_X86_REG_EDI, 0x290000)
    record(_exec_le1_capture_edd5(mu, 0xF89B, {0xF8B3}))

    # 16. 0x11886 (via 117C5 rebellion/betrayal)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x6BA, struct.pack("<I", 0x280000))
    mu.mem_write(0x6AA, struct.pack("<I", 0x2A0000))
    mu.mem_write(0xED20, struct.pack("<I", 0x280000 + 5 * 0x1A35))
    mu.mem_write(0x280000 + 5 * 0x1A35, b"\x05")  # rebel slot 5
    # victim 0 empty chain so loop exits cleanly to 11879 -> 11886
    mu.mem_write(0x97A + 0x0E, struct.pack("<I", 0))
    mu.mem_write(0x97A + 0x09, struct.pack("<I", 0))
    mu.reg_write(UC_X86_REG_EAX, 0)  # victim 0

    def stub_116ba(uc: Uc) -> None:
        uc.reg_write(UC_X86_REG_ECX, 0x97A + 5 * 0xF5)
        set_zf1(uc)

    record(_exec_le1_capture_edd5(mu, 0x117C5, set(), {0x116BA: stub_116ba}))

    # 17. 0x12121 (via 1210F inside 120F0)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.reg_write(UC_X86_REG_ESI, 0x290000)
    mu.reg_write(UC_X86_REG_EDX, 0)
    record(_exec_le1_capture_edd5(mu, 0x1210F, {0x12126}, {0x124D8: set_zf0}))

    # 18. 0x21EC6 (via 21EB7 inside 21E99)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x280000, b"\x03")
    mu.reg_write(UC_X86_REG_ESI, 0x280000)
    mu.reg_write(UC_X86_REG_ECX, 0x97A + 3 * 0xF5)
    mu.reg_write(UC_X86_REG_EAX, 10)
    record(_exec_le1_capture_edd5(mu, 0x21EB7, {0x21ECC}))

    # 19. 0x2337A (via 23370 inside 2323A)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x280000, b"\x03")
    mu.reg_write(UC_X86_REG_ESI, 0x280000)
    mu.reg_write(UC_X86_REG_EAX, 0x0000)  # ah=0 (other != 3)
    record(_exec_le1_capture_edd5(mu, 0x23370, {0x23381}))

    # 20. 0x234D0 (via 234BB inside 2323A)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0xED2C, b"\x03")
    mu.mem_write(0x280000 + 0x35, struct.pack("<I", 1000))
    mu.mem_write(0x280000 + 0x19F1, struct.pack("<I", 2000))
    mu.reg_write(UC_X86_REG_ESI, 0x280000)
    mu.reg_write(UC_X86_REG_EBX, 0)
    record(_exec_le1_capture_edd5(mu, 0x234BB, {0x23538}))

    # 21. 0x23533 (via 2352D inside 2323A)
    mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
    mu.mem_write(0x280000, b"\x03")
    mu.reg_write(UC_X86_REG_ESI, 0x280000)
    mu.reg_write(UC_X86_REG_EBX, 0)
    record(_exec_le1_capture_edd5(mu, 0x2352D, {0x23538}))

    # 22..31. All 10 EDD5 calls inside 23667 (AI plan executor)
    plan_entries = [
        (0x23750, {0x23A49}, False),  # 2376E -> 0x05
        (0x237BC, {0x237D4}, True),   # 237CF -> 0x02 (ee69 hit)
        (0x237E0, {0x237F8}, True),   # 237F3 -> 0x08 (ee69 hit)
        (0x2383E, {0x23A49}, False),  # 23854 -> 0x04
        (0x23873, {0x23714, 0x23778}, True),  # 2388D -> 0x01
        (0x238AC, {0x23714, 0x2386D}, True),  # 238C2 -> 0x07
        (0x23950, {0x23960}, False),  # 2395B -> 0x06
        (0x2397A, {0x23714, 0x2399A}, True),  # 23990 -> 0x07
        (0x239A0, {0x23714, 0x237F8}, True),  # 239BA -> 0x01
        (0x23A1E, {0x23974}, False),  # 23A29 -> 0x00
    ]
    for entry, stops, need_ee69 in plan_entries:
        mu = _make_le1_uc(game_dir, le1_patches, le3_patches)
        mu.mem_write(0xED2C, b"\x03")
        mu.mem_write(0xED2D, struct.pack("<I", 0x97A + 3 * 0xF5))
        mu.mem_write(0x280000, b"\x03")
        plan = bytearray(0x20)
        plan[0] = 1
        plan[4] = 0  # target participant 0
        mu.mem_write(0x290000, bytes(plan))
        mu.mem_write(0xED28, struct.pack("<I", 0x290000))
        mu.reg_write(UC_X86_REG_ESI, 0x280000)
        mu.reg_write(UC_X86_REG_EDI, 0x290000)
        mu.reg_write(UC_X86_REG_EAX, 0)
        stubs = {}
        if need_ee69:
            def stub_ee69_hit(uc: Uc) -> None:
                uc.reg_write(UC_X86_REG_EDI, 0x290200)
                set_zf0(uc)
            stubs[0xEE69] = stub_ee69_hit
        record(_exec_le1_capture_edd5(mu, entry, stops, stubs))

    out: list[dict[str, Any]] = []
    for addr in sorted(by_site):
        seen_types = sorted({c["al"] for c in by_site[addr]})
        sample = by_site[addr][0]
        meta = LE1_META[addr]
        out.append(
            {
                "addr": f"0x{addr:X}",
                "addr_int": addr,
                "proc": meta["proc"],
                "types": seen_types,
                "sample_ah": sample["ah"],
                "sample_bl": sample["bl"],
                "condition": meta["condition"],
                "port_symbol": meta["port_symbol"],
                "port_file": meta["port_file"],
                "autonomous_war": meta["autonomous_war"],
            }
        )
    return out


# Hermit / WRK script metadata by address range
WRK_SECTIONS: list[tuple[int, int, str, str, str]] = [
    (0x8EC, 0xD2E, "Руфин (ARMY__03:13)", "OriginalRufin.Step", "scripts/OriginalRufin.cs"),
    (0xDBF, 0x11FD, "Онис (ARMY__03:14)", "OriginalOnis.Step", "scripts/OriginalOnis.cs"),
    (0x1297, 0x162E, "Ирвил (ARMY__03:15)", "OriginalIrvil.Step", "scripts/OriginalIrvil.cs"),
    (0x16C8, 0x1A08, "Мирон (ARMY__03:16)", "OriginalMiron.Step", "scripts/OriginalMiron.cs"),
    (0x1A6E, 0x1CD8, "Магус (ARMY__03:17)", "OriginalMagus.Step", "scripts/OriginalMagus.cs"),
    (0x1D72, 0x1ED3, "Кевин (ARMY__03:18)", "OriginalKevin.Step", "scripts/OriginalKevin.cs"),
    (0x1F39, 0x2077, "Гарик (ARMY__03:19)", "OriginalGarik.Step", "scripts/OriginalGarik.cs"),
    (0x2111, 0x2433, "Эфил (ARMY__03:20)", "OriginalEfil.Step", "scripts/OriginalEfil.cs"),
    (0x2499, 0x2676, "Кочет (ARMY__03:21)", "OriginalKochet.Step", "scripts/OriginalKochet.cs"),
    (0x2F75, 0x3010, "Взрывы магов (эффекты)", "OriginalObjectScripts.MageBlast", "scripts/OriginalObjectScripts.cs"),
]


def _section_for_wrk(off: int) -> tuple[str, str, str]:
    for lo, hi, name, sym, pf in WRK_SECTIONS:
        if lo <= off <= hi:
            return name, sym, pf
    raise ValueError(f"Unknown ARMY__03.WRK offset 0x{off:X}")


def execute_all_wrk_senders(
    game_dir: Path,
    wrk_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    """Execute ALL 79 ARMY__03.WRK fs:[0x143] -> EE38 -> EDD5 call sites in live Unicorn."""
    constants = source_constants(game_dir)
    report, code = analyze(game_dir)
    wrk_buf = bytearray((game_dir / "ARMY__03.WRK").read_bytes())
    for off, data in (wrk_patches or []):
        wrk_buf[off : off + len(data)] = data
    wrk = bytes(wrk_buf)

    hit_sites: dict[int, dict[str, int]] = {}

    def run_hermit_configs(
        entry: int,
        end: int,
        rec_size: int,
        configs: list[dict[str, Any]],
    ) -> None:
        vh.HermitOracle.RANGES = {
            "hermit": (
                [
                    (0x124D8, 0x124FD),
                    (0xEE38, 0xEE49),
                    (0xEE69, 0xEEA3),
                    (0x11BE0, 0x11C1A),
                    (0x6877, 0x68A0),
                    (0x68BD, 0x68D8),
                    (0x9E41, 0x9E69),
                ],
                [(entry, end)],
            )
        }
        o = vh.HermitOracle(code, report["fs_assignments"], constants)
        o.cpu.mem_write(o.WRK, wrk)
        cur: dict[str, Any] = {}

        def reg(r: int) -> int:
            return o.cpu.reg_read(r)

        def noop() -> None:
            o.ret()

        def reveal() -> None:
            keep = struct.unpack("<I", bytes(o.cpu.mem_read(reg(UC_X86_REG_ESP) + 4, 4)))[0]
            o.ret()
            o.cpu.reg_write(UC_X86_REG_EDX, keep)

        def edd5_hook() -> None:
            esp = reg(UC_X86_REG_ESP)
            ret_wrk = struct.unpack("<I", bytes(o.cpu.mem_read(esp + 16, 4)))[0] - o.WRK - 6
            eax = reg(UC_X86_REG_EAX)
            ebx = reg(UC_X86_REG_EBX)
            hit_sites.setdefault(
                ret_wrk,
                {"al": eax & 0xFF, "ah": (eax >> 8) & 0xFF, "bl": ebx & 0xFF},
            )
            o.ret()

        def scan() -> None:
            o.cpu.reg_write(UC_X86_REG_EDI, o.POOL + 0x40 * cur.get("scan_obj", 0))
            ef = reg(UC_X86_REG_EFLAGS)
            o.cpu.reg_write(UC_X86_REG_EFLAGS, (ef | 0x40) if cur.get("scan_zf", 1) else (ef & ~0x40))
            o.ret()

        def spot() -> None:
            o.cpu.reg_write(UC_X86_REG_ECX, 0x200)
            o.cpu.reg_write(UC_X86_REG_EDX, 0x200)
            o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) | 0x40)
            o.ret()

        def free_regions() -> None:
            o.cpu.reg_write(UC_X86_REG_EAX, cur.get("free", 0))
            o.ret()

        def nearest() -> None:
            o.cpu.reg_write(UC_X86_REG_EDI, o.POOL)
            o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) | 0x40)
            o.ret()

        def create() -> None:
            o.cpu.reg_write(UC_X86_REG_EDI, o.POOL + 0x600)
            o.cpu.reg_write(UC_X86_REG_EFLAGS, reg(UC_X86_REG_EFLAGS) | 0x40)
            o.ret()

        def territory() -> None:
            o.cpu.reg_write(UC_X86_REG_EDI, 0x1F45)
            o.ret()

        def standard_actions() -> None:
            o.cpu.emu_stop()
            o.stopped = True

        o.stubs = {
            0xC439: nearest,
            0xD1BA: noop,
            0x11CC9: free_regions,
            0x10AD2: spot,
            0x43E5: noop,
            0xEDD5: edd5_hook,
            0x11C3D: reveal,
            0x11C73: noop,
            0xD895: scan,
            0xA758: create,
            0x103EC: noop,
            0x98CC: noop,
            0x81D9: noop,
            0x11C1A: territory,
            0x90E9: noop,
            0x8227: standard_actions,
            0xBEBB: noop,
            0xAE3A: noop,
        }

        for cfg in configs:
            cur.clear()
            cur.update(cfg)
            o.prepare(32, 32)
            o.mode = "hermit"
            o.boundary = None
            owner = 2
            player = 0
            count = 3
            o.cpu.mem_write(0x6BA, struct.pack("<I", o.PARTICIPANTS))
            o.cpu.mem_write(0x6AA, struct.pack("<I", o.POOL))
            o.cpu.mem_write(0x6C6, bytes([count]))
            o.cpu.mem_write(o.FS + 0x142, bytes([count]))
            o.cpu.mem_write(o.FS + 0x10, bytes([cfg.get("tick", 0)]))
            o.cpu.mem_write(o.FS + 0x17F, struct.pack("<I", cfg.get("time", 5000)))
            o.cpu.mem_write(o.FS + 4, struct.pack("<I", 2048))
            o.cpu.mem_write(o.FS + 0, struct.pack("<I", 2048))
            o.cpu.mem_write(o.FS + 8, struct.pack("<I", o.POOL))
            o.cpu.mem_write(o.POOL, bytes(0x2000))
            for army in range(4):
                o.cpu.mem_write(0x6CA + 0x56 * army + 4, struct.pack("<I", o.DAT + army * 0x2000))
                for index in range(0x20):
                    raw = bytearray(0xAB)
                    raw[0x46] = 10
                    if index == 2:
                        struct.pack_into("<I", raw, 0x40, 8)  # building flag
                    o.cpu.mem_write(o.DAT + army * 0x2000 + index * 0xAB, bytes(raw))

            objs = cfg.get("objects", [])
            for k, g in enumerate(objs):
                raw = bytearray(0x40)
                raw[0] = g.get("army", 3)
                raw[3] = g.get("owner", owner)
                raw[0x0D] = g.get("layer", 0)
                raw[0x0E] = g["template"]
                raw[0x19] = g.get("hp", 100)
                struct.pack_into("<I", raw, 0x10, 0x40)
                o.cpu.mem_write(o.POOL + 0x40 * k, bytes(raw))
                if "flags" in g:
                    o.cpu.mem_write(
                        o.DAT + raw[0] * 0x2000 + raw[0x0E] * 0xAB + 0x40,
                        struct.pack("<I", g["flags"]),
                    )
            o.cpu.mem_write(
                0x1F45,
                b"".join(struct.pack("<I", o.POOL + 0x40 * i) for i in cfg.get("territory", []))
                + bytes(4),
            )

            for p in range(count):
                part = bytearray(0xF5)
                for s_i in range(8):
                    part[0x34 + 14 * s_i] = 0xFF
                if p == owner:
                    part[0xB9 + player] = cfg.get("rel", 1)
                    for idx, it in enumerate(cfg.get("owner_items", [])):
                        part[0xCD + idx] = it
                elif p == player:
                    part[0xB9 + owner] = cfg.get("rel", 1)
                    for idx, it in enumerate(cfg.get("player_items", [])):
                        part[0xCD + idx] = it
                    for idx, q in enumerate(cfg.get("player_queue", [])):
                        part[0x34 + 14 * idx] = q
                        part[0x34 + 14 * idx + 9] = owner
                struct.pack_into("<I", part, 0x0E, 0)
                struct.pack_into("<I", part, 0x09, 0x40 * len(objs))
                o.cpu.mem_write(0x97A + 0xF5 * p, bytes(part))

            hrec = bytearray(rec_size)
            hrec[0] = 3
            hrec[3] = owner
            hrec[0x19] = cfg.get("hp", 100)
            for off_hex, val in cfg.get("masks", {}).items():
                struct.pack_into("<I", hrec, int(off_hex, 16), val)
            if rec_size > 0x50:
                struct.pack_into("<I", hrec, 0x4D, cfg.get("deadline", 1000))
            o.cpu.mem_write(o.POOL + 0x1000, bytes(hrec))
            o.cpu.reg_write(UC_X86_REG_ESI, o.POOL + 0x1000)
            o.cpu.reg_write(UC_X86_REG_EDI, o.POOL + 0x1000)
            o.cpu.reg_write(UC_X86_REG_EAX, 0x0100)  # AH = 1
            o.cpu.reg_write(UC_X86_REG_EBX, 7)
            o.run(o.WRK + entry)

    atk_obj = [{"army": 2, "owner": 0, "template": 1}]

    # 1. Rufin (0x8EC): 14 sites
    run_hermit_configs(
        0x8EC,
        0xD2E,
        0x50,
        [
            {"masks": {"4b": 1}},  # 995 (28h)
            {"player_items": [9]},  # 9C0 (2Eh)
            {"player_items": [0x0B]},  # 9E1 (3Bh)
            {"owner_items": []},  # A12 (21h)
            {"owner_items": [], "player_items": [6]},  # A29 (22h)
            {"owner_items": [6]},  # A5A (29h)
            {"owner_items": [6], "player_items": [7]},  # A71 (2Ah)
            {"owner_items": [6, 7], "player_items": [8]},  # A97 (2Dh)
            {"rel": 2, "hp": 50, "scan_zf": 0, "objects": atk_obj},  # AFD (59h) + B46 (38h)
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # B12 (5Ah)
            {"rel": 2, "hp": 50, "masks": {"3f": 1}, "scan_zf": 0, "objects": atk_obj},  # B63 (25h)
            {"player_queue": [0x39], "objects": [{"army": 3, "owner": 2, "template": 0x0C}, {"army": 3, "owner": 2, "template": 0x0C}]},  # BE0 (96h)
            {"player_queue": [0x5A], "masks": {"4b": 1}},  # C91 (5Dh)
        ],
    )

    # 2. Onis (0xDBF): 14 sites
    run_hermit_configs(
        0xDBF,
        0x11FD,
        0x50,
        [
            {"masks": {"4b": 1}},  # E68 (28h)
            {"player_items": [9]},  # E93 (2Eh)
            {"player_items": [0x0A]},  # EB4 (3Dh)
            {"owner_items": []},  # EE5 (41h)
            {"owner_items": [], "player_items": [0x0C]},  # EFC (42h)
            {"owner_items": [0x0C]},  # F2D (45h)
            {"owner_items": [0x0C], "player_items": [0x0D]},  # F44 (46h)
            {"owner_items": [0x0C, 0x0D], "player_items": [8]},  # F6A (2Dh)
            {"rel": 2, "hp": 50, "scan_zf": 0, "objects": atk_obj},  # FCD (59h) + 1016 (4Fh)
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # FE2 (5Ah)
            {"rel": 2, "hp": 50, "masks": {"3f": 1}, "scan_zf": 0, "objects": atk_obj},  # 102D (25h)
            {"player_queue": [0x50], "objects": [{"army": 3, "owner": 2, "template": 5}] * 6},  # 108D (98h)
            {"player_queue": [0x5A], "masks": {"4b": 1}},  # 1169 (5Dh)
        ],
    )

    # 3. Irvil (0x1297): 13 sites
    run_hermit_configs(
        0x1297,
        0x162E,
        0x50,
        [
            {"masks": {"4b": 1}},  # 1340 (28h)
            {"player_items": [0x0B]},  # 136B (3Bh)
            {"player_items": [0x0A]},  # 138C (3Dh)
            {"owner_items": []},  # 13BD (52h)
            {"owner_items": [], "player_items": [0x0E]},  # 13D4 (53h)
            {"owner_items": [0x0E]},  # 1405 (45h)
            {"owner_items": [0x0E], "player_items": [0x0D]},  # 141C (46h)
            {"owner_items": [0x0E, 0x0D], "player_items": [8]},  # 1442 (2Dh)
            {"rel": 2, "hp": 50, "owner_items": [0x10], "scan_zf": 0, "objects": atk_obj},  # 14A8 (59h) + 14FB (5Fh)
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # 14BD (5Ah)
            {"rel": 2, "hp": 50, "owner_items": [], "scan_zf": 0, "objects": atk_obj},  # 1512 (25h)
            {"player_queue": [0x5A], "masks": {"4b": 1}},  # 159A (5Dh)
        ],
    )

    # 4. Miron (0x16C8): 9 sites
    run_hermit_configs(
        0x16C8,
        0x1A08,
        0x54,
        [
            {"player_queue": [0x50], "objects": [{"army": 3, "owner": 2, "template": 4}, {"army": 3, "owner": 2, "template": 4}]},  # 177F (97h)
            {"player_queue": [0x74]},  # 17F7 (76h)
            {"rel": 2, "hp": 50, "owner_items": [], "player_queue": [0x59]},  # 1875 (64h)
            {"rel": 2, "hp": 50, "owner_items": [], "player_items": [9]},  # 1885 (67h)
            {"rel": 2, "hp": 50, "owner_items": [9], "player_queue": [0x59]},  # 18BC (6Ah)
            {"rel": 2, "hp": 50, "owner_items": [9], "player_items": [0x0B]},  # 18CC (6Dh)
            {"rel": 2, "hp": 50, "owner_items": [9, 0x0B], "scan_zf": 0, "objects": atk_obj},  # 1901 (92h)
            {"rel": 1, "hp": 0x78, "time": 5000, "deadline": 1000, "masks": {"45": 1}},  # 1970 (77h)
            {"rel": 1, "hp": 0x78, "time": 5000, "deadline": 1000, "masks": {"45": 0}},  # 197A (78h)
        ],
    )

    # 5. Magus (0x1A6E): 6 sites
    run_hermit_configs(
        0x1A6E,
        0x1CD8,
        0x50,
        [
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # 1B1A (5Ah)
            {"rel": 2, "hp": 50},  # 1B27 (59h)
            {"rel": 1, "masks": {"4b": 1}, "free": 3},  # 1B45 (79h)
            {"rel": 1, "masks": {"4b": 1}, "free": 7},  # 1B97 (7Ah)
            {"rel": 1, "player_items": [0x14]},  # 1BA7 (80h)
            {"rel": 1, "player_queue": [0x81]},  # 1BD6 (94h)
        ],
    )

    # 6. Kevin (0x1D72): 4 sites
    run_hermit_configs(
        0x1D72,
        0x1ED3,
        0x50,
        [
            {"rel": 1, "masks": {"4b": 1}},  # 1E15 (83h)
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # 1E2C (5Ah)
            {"rel": 2, "hp": 50},  # 1E36 (59h)
            {"rel": 1, "player_queue": [0x85]},  # 1E5F (86h)
        ],
    )

    # 7. Garik (0x1F39): 3 sites
    run_hermit_configs(
        0x1F39,
        0x2077,
        0x50,
        [
            {"rel": 1, "masks": {"4b": 1}},  # 1FCC (79h)
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # 1FE9 (5Ah)
            {"rel": 2, "hp": 50},  # 1FF3 (59h)
        ],
    )

    # 8. Efil (0x2111): 8 sites
    run_hermit_configs(
        0x2111,
        0x2433,
        0x54,
        [
            {"player_queue": [0x50], "objects": [{"army": 3, "owner": 2, "template": 7}] * 8},  # 21C8 (97h)
            {"rel": 2, "hp": 50, "owner_items": [], "player_queue": [0x59]},  # 2296 (64h)
            {"rel": 2, "hp": 50, "owner_items": [], "player_items": [9]},  # 22A6 (67h)
            {"rel": 2, "hp": 50, "owner_items": [9], "player_queue": [0x59]},  # 22DD (87h)
            {"rel": 2, "hp": 50, "owner_items": [9], "player_items": [0x0A]},  # 22ED (8Ah)
            {"rel": 2, "hp": 50, "owner_items": [9, 0x0A], "scan_zf": 0, "objects": atk_obj},  # 2322 (92h)
            {"rel": 1, "hp": 0x78, "time": 5000, "deadline": 1000, "masks": {"45": 1}},  # 239B (77h)
            {"rel": 1, "hp": 0x78, "time": 5000, "deadline": 1000, "masks": {"45": 0}},  # 23A5 (78h)
        ],
    )

    # 9. Kochet (0x2499): 5 sites
    run_hermit_configs(
        0x2499,
        0x2676,
        0x50,
        [
            {"rel": 2, "hp": 50},  # 2534 (59h)
            {"rel": 2, "hp": 50, "player_queue": [0x59]},  # 2549 (5Ah)
            {"rel": 1, "masks": {"4b": 1}},  # 257F (7Ah)
            {"rel": 1, "player_items": [0x14]},  # 258F (80h)
            {"rel": 1, "player_queue": [0x81]},  # 25B7 (90h)
        ],
    )

    # 10. Three mage blasts (2F75, 2FA7, 2FD9): 3 sites (2FA0, 2FD2, 3004)
    vh.HermitOracle.RANGES = {
        "hermit": ([(0xEE38, 0xEE49)], [(0x2F75, 0x3010)])
    }
    ob = vh.HermitOracle(code, report["fs_assignments"], constants)
    ob.cpu.mem_write(ob.WRK, wrk)

    def blast_scan() -> None:
        victim = bytearray(0x40)
        victim[3] = 0
        ob.cpu.mem_write(ob.POOL + 0x200, bytes(victim))
        ob.cpu.reg_write(UC_X86_REG_EDI, ob.POOL + 0x200)
        ob.cpu.reg_write(UC_X86_REG_EFLAGS, ob.cpu.reg_read(UC_X86_REG_EFLAGS) & ~0x40)  # ZF=0 (found)
        ob.ret()

    def blast_edd5() -> None:
        esp = ob.cpu.reg_read(UC_X86_REG_ESP)
        ret_wrk = struct.unpack("<I", bytes(ob.cpu.mem_read(esp + 16, 4)))[0] - ob.WRK - 6
        eax = ob.cpu.reg_read(UC_X86_REG_EAX)
        ebx = ob.cpu.reg_read(UC_X86_REG_EBX)
        hit_sites[ret_wrk] = {"al": eax & 0xFF, "ah": (eax >> 8) & 0xFF, "bl": ebx & 0xFF}
        ob.ret()

    ob.stubs = {0xD895: blast_scan, 0xEDD5: blast_edd5}
    for b_entry in (0x2F75, 0x2FA7, 0x2FD9):
        ob.prepare(32, 32)
        ob.mode = "hermit"
        ob.boundary = None
        parent = bytearray(0x40)
        parent[3] = 6
        struct.pack_into("<II", parent, 4, 100, 100)
        ob.cpu.mem_write(ob.POOL + 0x100, bytes(parent))
        fx = bytearray(0x30)
        ob.cpu.mem_write(ob.POOL + 0x500, bytes(fx))
        ob.cpu.reg_write(UC_X86_REG_EDI, ob.POOL + 0x500)
        ob.cpu.reg_write(UC_X86_REG_EBX, ob.POOL + 0x100)
        ob.cpu.reg_write(UC_X86_REG_EAX, 0)
        ob.run(ob.WRK + b_entry)

    out: list[dict[str, Any]] = []
    for off in sorted(hit_sites):
        sec_name, port_sym, port_file = _section_for_wrk(off)
        info = hit_sites[off]
        out.append(
            {
                "file": "ARMY__03.WRK",
                "offset": f"0x{off:X}",
                "offset_int": off,
                "script": sec_name,
                "type": info["al"],
                "sample_ah": info["ah"],
                "sample_bl": info["bl"],
                "port_symbol": port_sym,
                "port_file": port_file,
            }
        )
    return out


def execute_ef3f_tables(
    game_dir: Path,
    le3_patches: list[tuple[int, bytes]] | None = None,
) -> list[dict[str, Any]]:
    """Execute real LE:1 EF3F across all 4 reaction tables (DDBh, E23h, E6Bh, EB3h) x 36 relation pairs."""
    tables = [
        ("0xDDB", 0xDDB, "F000/F057 (война)"),
        ("0xE23", 0xE23, "F072 (союз)"),
        ("0xE6B", 0xE6B, "F09C (вассалитет)"),
        ("0xEB3", 0xEB3, "F0F3 (мир/разрыв)"),
    ]
    rows: list[dict[str, Any]] = []
    for t_hex, t_addr, t_label in tables:
        for rel_bh in range(6):
            for rel_bl in range(6):
                mu = _make_le1_uc(game_dir, le3_patches=le3_patches)
                mu.mem_write(0xDD7, struct.pack("<I", 0))
                mu.mem_write(0x6C6, b"\x04")
                mu.mem_write(0x6BA, struct.pack("<I", 0x280000))
                # Mark participant 3 dead so only third party d=2 participates cleanly
                mu.mem_write(0x280000 + 3 * 0x1A35 + 5, b"\x01")
                mu.mem_write(0x97A + 2 * 0xF5 + 0xB9 + 0, bytes([rel_bl]))
                mu.mem_write(0x97A + 2 * 0xF5 + 0xB9 + 1, bytes([rel_bh]))
                mu.reg_write(UC_X86_REG_EBX, (1 << 8) | 0)  # bl=0, bh=1
                mu.reg_write(UC_X86_REG_EBP, t_addr)
                caps = _exec_le1_capture_edd5(mu, 0xEF3F, set())
                for c in caps:
                    rows.append(
                        {
                            "table": t_hex,
                            "trigger": t_label,
                            "rel_to_bh": rel_bh,
                            "rel_to_bl": rel_bl,
                            "call_site": f"0x{c['call_site']:X}",
                            "type": c["al"],
                            "ah_third_party": c["ah"],
                            "bl_recipient": c["bl"],
                        }
                    )
    return rows


def verify_port_symbols(
    le1_rows: list[dict[str, Any]],
    wrk_rows: list[dict[str, Any]],
    root: Path = ROOT,
) -> None:
    seen: set[tuple[str, str]] = set()
    for r in le1_rows + wrk_rows:
        sym = r["port_symbol"].split(" ")[0]
        pf = r["port_file"]
        if (sym, pf) in seen:
            continue
        seen.add((sym, pf))
        path = root / pf
        if not path.exists():
            raise RuntimeError(f"Port file {pf} not found for {sym}")
        text = path.read_text(encoding="utf-8")
        cls, _, member = sym.partition(".")
        if not re.search(rf"\b(?:class|struct|record)\s+{re.escape(cls)}\b", text):
            raise RuntimeError(f"Port type {cls} not found in {pf}")
        if member and not re.search(rf"\b{re.escape(member)}\b", text):
            raise RuntimeError(f"Port member {sym} not found in {pf}")


def build_payload(game_dir: Path, root: Path = ROOT) -> dict[str, Any]:
    binary = scan_binary_call_sites(game_dir)
    catalog = load_diplomacy_catalog(root)
    le1_rows = execute_all_le1_senders(game_dir)
    wrk_rows = execute_all_wrk_senders(game_dir)
    ef3f_rows = execute_ef3f_tables(game_dir)

    # Assert 100% coverage of all 31 LE:1 calls and all 79 WRK calls!
    exec_le1 = {r["addr_int"] for r in le1_rows}
    if exec_le1 != set(binary["le1_calls"]):
        missing = sorted(set(binary["le1_calls"]) - exec_le1)
        raise RuntimeError(f"LE:1 EDD5 coverage mismatch! Missing: {[hex(x) for x in missing]}")
    exec_wrk = {r["offset_int"] for r in wrk_rows}
    expected_wrk = set(binary["wrk_calls"].get("ARMY__03.WRK", []))
    if exec_wrk != expected_wrk:
        missing = sorted(expected_wrk - exec_wrk)
        raise RuntimeError(f"WRK FS:143 coverage mismatch! Missing: {[hex(x) for x in missing]}")

    verify_port_symbols(le1_rows, wrk_rows, root)

    # Enrich with catalog text & handler
    def enrich_type(tp: int) -> dict[str, Any]:
        info = catalog.get(tp, {"handler": 0, "handler_hex": "0x0000", "text": "(нет в таблице)"})
        return {"type": tp, "type_hex": f"0x{tp:02X}", "handler_hex": info["handler_hex"], "text": info["text"]}

    for r in le1_rows:
        r["type_details"] = [enrich_type(t) for t in r["types"]]
        r["declares_war"] = any(catalog.get(t, {}).get("handler") in (0xF000, 0xF057) for t in r["types"])
        del r["addr_int"]

    for r in wrk_rows:
        det = enrich_type(r["type"])
        r["type_hex"] = det["type_hex"]
        r["handler_hex"] = det["handler_hex"]
        r["text"] = det["text"]
        r["declares_war"] = catalog.get(r["type"], {}).get("handler") in (0xF000, 0xF057)
        del r["offset_int"]

    for r in ef3f_rows:
        det = enrich_type(r["type"])
        r["type_hex"] = det["type_hex"]
        r["handler_hex"] = det["handler_hex"]
        r["text"] = det["text"]
        r["declares_war"] = catalog.get(r["type"], {}).get("handler") in (0xF000, 0xF057)

    # Build separate list of messages declaring war on the player WITHOUT player action
    autonomous_war_sources: list[dict[str, Any]] = []
    for r in le1_rows:
        if r["declares_war"] and r["autonomous_war"]:
            for d in r["type_details"]:
                if d["handler_hex"] in ("0xF000", "0xF057"):
                    autonomous_war_sources.append(
                        {
                            "source": f"LE1:{r['addr']} ({r['proc']})",
                            "type_hex": d["type_hex"],
                            "handler_hex": d["handler_hex"],
                            "text": d["text"],
                            "condition": r["condition"],
                            "port_symbol": f"{r['port_symbol']} ({r['port_file']})",
                        }
                    )
    # Also include EF3F war types (0x14..0x19, 0x1E)
    ef3f_war_by_type: dict[int, dict[str, Any]] = {}
    for r in ef3f_rows:
        if r["declares_war"]:
            e = ef3f_war_by_type.setdefault(
                r["type"],
                {
                    "type_hex": r["type_hex"],
                    "handler_hex": r["handler_hex"],
                    "text": r["text"],
                    "tables": set(),
                    "sites": set(),
                },
            )
            e["tables"].add(f"{r['table']} {r['trigger']}")
            e["sites"].add(r["call_site"])
    for tp in sorted(ef3f_war_by_type):
        e = ef3f_war_by_type[tp]
        autonomous_war_sources.append(
            {
                "source": f"LE1:EF3F ({', '.join(sorted(e['sites']))})",
                "type_hex": e["type_hex"],
                "handler_hex": e["handler_hex"],
                "text": e["text"],
                "condition": "Реакция 3-й стороны в " + "; ".join(sorted(e["tables"])),
                "port_symbol": "OriginalDiplomacyRules.ReactAt (scripts/OriginalDiplomacyRules.cs)",
            }
        )
    # Include WRK war messages that fire on territory entry / timer expiry / betrayal
    for r in wrk_rows:
        if r["declares_war"]:
            cond = {
                0x28: "Постройка игроком на земле отшельника (без разрешения)",
                0x77: "Истёк срок обещания отшельнику Мирону/Эфилу (таймер +4D)",
                0x78: "Истёк срок перемирия с Мироном/Эфилом (таймер +4D)",
                0x79: "Присутствие на земле Магуса (при < 5 свободных регионов) или Гарика",
                0x90: "Кочет обманывает игрока после передачи синего кристалла (81h → 90h)",
            }.get(r["type"], "Условие скрипта отшельника")
            autonomous_war_sources.append(
                {
                    "source": f"{r['file']}:{r['offset']} ({r['script']})",
                    "type_hex": r["type_hex"],
                    "handler_hex": r["handler_hex"],
                    "text": r["text"],
                    "condition": cond,
                    "port_symbol": f"{r['port_symbol']} ({r['port_file']})",
                }
            )

    return {
        "schema_version": 1,
        "task": "G135",
        "binary": {
            "exe_sha256": binary["exe_sha256"],
            "army03_wrk_sha256": binary["army03_wrk_sha256"],
            "le1_call_count": len(binary["le1_calls"]),
            "wrk_call_counts": {k: len(v) for k, v in binary["wrk_calls"].items()},
        },
        "le1_senders": le1_rows,
        "wrk_senders": wrk_rows,
        "ef3f_reactions": ef3f_rows,
        "war_without_attack": autonomous_war_sources,
    }


def _check_non_constant_columns(rows: list[list[str]], name: str) -> None:
    if not rows:
        raise RuntimeError(f"Table {name} is empty")
    if len(rows) < 2:
        return
    for col in range(len(rows[0])):
        if len({r[col] for r in rows}) == 1:
            raise RuntimeError(f"Table {name} column {col} is constant across all rows")


def render_report(payload: dict[str, Any]) -> str:
    b = payload["binary"]
    le1_rows = payload["le1_senders"]
    wrk_rows = payload["wrk_senders"]
    ef3f_rows = payload["ef3f_reactions"]
    war_list = payload["war_without_attack"]

    lines = [
        "# Все сообщения между народами (`EDD5`, `FS:143`, `EF3F`) — исполнено в Unicorn (G135)",
        "",
        "Оракул Unicorn: [`tools/message_senders_audit.py`](../tools/message_senders_audit.py) → [`tests/fixtures/message-senders.json`](../tests/fixtures/message-senders.json). Замена ручной таблицы G109.",
        "",
        "## Итог",
        "",
        f"- В `NORWIND.EXE` (`LE:1`, `sha256={b['exe_sha256'][:16]}…`) найден ровно **{b['le1_call_count']}** вызов `EDD5`; **все 31/31** исполнены в Unicorn с перехватом регистров `(AL, AH, BL)` на входе в `EDD5`.",
        f"- Во всех файлах `ARMY__00..05.WRK` найдено ровно **{sum(b['wrk_call_counts'].values())}** вызовов `FS:143` (`EE38 → EDD5`) — все **79/79** в `ARMY__03.WRK` (`sha256={b['army03_wrk_sha256'][:16]}…`), **все 79/79** исполнены в Unicorn через настоящие скрипты отшельников и магических взрывов.",
        f"- Процедура `EF3F` исполнена в Unicorn для всех 4 таблиц (`DDBh`, `E23h`, `E6Bh`, `EB3h`) × 36 пар отношений = **144** прогона → **{len(ef3f_rows)}** ненулевых реакций 3-х сторон.",
        "- **Исправлена ошибка G109:** типы `0Ah` и `0Bh` (дубликаты «Объявляю тебе войну») **нигде не передаются в `EDD5`** ни из `LE:1`, ни из `WRK` (в `2351E` `mov al, 0Ah` идёт в `1EB5C`, в `F3B9` `mov al, 0Bh` идёт в `1243A`).",
        "- **Важнейший пропуск порта:** `LE1:11886` (`117C5`, вызывается из `D3E5 → 1188F`) отправляет `0Fh` («Тебя предали %n1! Убили твоих людей и забрали золото!», обработчик `F000`) при мятеже — код переведён в `OriginalUnitActions.F117C5`/`F1188F`, но **не подключён к `Skirmish`**.",
        "",
        "## 1. Все 31 вызов `EDD5` в `NORWIND.LE1` (исполнено в Unicorn)",
        "",
        "| Адрес | Процедура | Тип `AL` (Unicorn) | Обработчик | Текст | Условие | Код порта (`scripts/`) |",
        "|---|---|---|---|---|---|---|",
    ]
    t1: list[list[str]] = []
    for r in le1_rows:
        if r["addr"] in ("0xED7D", "0xEDBF", "0xEE40"):
            tp_str = f"динамический (проба `0x{r['types'][0]:02X}`)"
        elif r["addr"] in ("0xEFA7", "0xEFB7"):
            tp_str = f"из таблицы `[EBP]` (проба `0x{r['types'][0]:02X}`)"
        else:
            tp_str = ", ".join(f"`{d['type_hex']}`" for d in r["type_details"])
        h_str = ", ".join(sorted({f"`{d['handler_hex']}`" for d in r["type_details"]}))
        tx_str = " / ".join(d["text"] for d in r["type_details"])
        row = [
            f"`{r['addr']}`",
            f"`{r['proc']}`",
            tp_str,
            h_str,
            tx_str,
            r["condition"],
            f"`{r['port_symbol']}` (`{r['port_file']}`)",
        ]
        t1.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(t1, "le1_senders")

    lines.extend(
        [
            "",
            "## 2. Все 79 вызовов `FS:143` (`EE38 → EDD5`) в `ARMY__03.WRK` (исполнено в Unicorn)",
            "",
            "| Смещение WRK | Скрипт | Тип `AL` | Обработчик | Текст | Символ порта |",
            "|---|---|---|---|---|---|",
        ]
    )
    t2: list[list[str]] = []
    for r in wrk_rows:
        row = [
            f"`{r['offset']}`",
            r["script"],
            f"`{r['type_hex']}`",
            f"`{r['handler_hex']}`",
            r["text"],
            f"`{r['port_symbol']}` (`{r['port_file']}`)",
        ]
        t2.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(t2, "wrk_senders")

    lines.extend(
        [
            "",
            "## 3. Реакции 3-х сторон `EF3F` по таблицам `DDBh`, `E23h`, `E6Bh`, `EB3h` (исполнено в Unicorn)",
            "",
            "| Таблица | Событие | `rel(3-й→BH)` | `rel(3-й→BL)` | Вызов `LE:1` | Тип `AL` | Обработчик | Текст |",
            "|---|---|---:|---:|---|---|---|---|",
        ]
    )
    t3: list[list[str]] = []
    for r in ef3f_rows:
        row = [
            f"`{r['table']}`",
            r["trigger"],
            str(r["rel_to_bh"]),
            str(r["rel_to_bl"]),
            f"`{r['call_site']}`",
            f"`{r['type_hex']}`",
            f"`{r['handler_hex']}`",
            r["text"],
        ]
        t3.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(t3, "ef3f_reactions")

    lines.extend(
        [
            "",
            "## 4. Сообщения, объявляющие войну (`F000` / `F057`) без приказа атаки игрока",
            "",
            "Ниже перечислены все доказанные исполнением пути, по которым народ может объявить войну игроку без щелчка «Атаковать» (`4F3B`) и без выбора «Объявить войну» в окне дипломатии (`ED7D`):",
            "",
            "| Источник | Тип | Обработчик | Текст | Условие | Порт |",
            "|---|---|---|---|---|---|",
        ]
    )
    t4: list[list[str]] = []
    for r in war_list:
        row = [
            f"`{r['source']}`",
            f"`{r['type_hex']}`",
            f"`{r['handler_hex']}`",
            r["text"],
            r["condition"],
            f"`{r['port_symbol']}`",
        ]
        t4.append(row)
        lines.append("| " + " | ".join(row) + " |")
    _check_non_constant_columns(t4, "war_without_attack")

    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G135: live Unicorn audit of all EDD5 / FS:143 / EF3F senders.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    gdir = game_dir_from_env()
    if args.write:
        if gdir is None:
            print("ERROR: NORTHWIND_GAME must point to directory containing NORWIND.EXE", file=sys.stderr)
            return 2
        payload = build_payload(gdir, ROOT)
        OUT_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        OUT_FIXTURE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        OUT_DOC.write_text(render_report(payload), encoding="utf-8")
        print(
            f"wrote {OUT_FIXTURE.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)} "
            f"({len(payload['le1_senders'])} LE1, {len(payload['wrk_senders'])} WRK, {len(payload['ef3f_reactions'])} EF3F)"
        )
        return 0

    if not OUT_FIXTURE.exists() or not OUT_DOC.exists():
        print("ERROR: fixture or doc missing", file=sys.stderr)
        return 1
    stored_text = OUT_FIXTURE.read_text(encoding="utf-8")
    stored = json.loads(stored_text)

    if gdir is not None:
        fresh = build_payload(gdir, ROOT)
        fresh_text = json.dumps(fresh, ensure_ascii=False, indent=2) + "\n"
        if fresh_text != stored_text:
            print("ERROR: live Unicorn re-execution diverged from stored fixture", file=sys.stderr)
            return 1
        print("Live Unicorn re-execution matched stored fixture byte-for-byte.")
        payload = fresh
    else:
        payload = stored

    rendered = render_report(payload)
    if OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"ERROR: {OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print(
        f"OK: message-senders ({len(payload['le1_senders'])} LE1, {len(payload['wrk_senders'])} WRK, {len(payload['ef3f_reactions'])} EF3F)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
