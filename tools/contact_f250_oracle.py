#!/usr/bin/env python3
"""G45: Unpatched Unicorn oracle for D895 (FS:17B), EDD5/EE69, F250 (first contact), and EEBB (queue expiry).

Also scans scripts/*.cs and tests/*.cs dynamically for manual Diplomacy.Relations / Contact overrides
and generates:
- tests/fixtures/contact-f250-oracle.json
- docs/contact.md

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
FIXTURE_PATH = REPO / "tests/fixtures/contact-f250-oracle.json"
DOC_PATH = REPO / "docs/contact.md"

BASE = 0x100000
STOP = 0x150000
STACK_TOP = 0x90000
OBJ_POOL = 0x40000
OCC_BASE = 0x50000
MAP_TILES = 0x60000
TERRAIN_PROPS = 0x64000
DAT_ARMY2_BASE = 0x70000

MAP_W = 16
MAP_H = 16
PART_BASE = 0x97A
PART_STRIDE = 0xF5
QUEUE_OFF = 0x34
QUEUE_SLOTS = 8
QUEUE_STRIDE = 0x0E
REL_OFF = 0xB9
HOSTILE_OFF = 0x12
MSG_TABLE = 0x0EFB
MSG_STRIDE = 0x13

# Real ARMY__02.DAT militia/warrior template index (template 0: foot soldier, sight/attack valid)
TEMPLATE_IDX = 0


def _make_cpu(game_dir: Path) -> tuple[Any, bytes, dict[str, str]]:
    tools_dir = str(REPO / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
    from unicorn import UC_ARCH_X86, UC_MODE_32, Uc

    exe_path = game_dir / "NORWIND.EXE"
    exe = exe_path.read_bytes()
    exe_sha = hashlib.sha256(exe).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE SHA-256: {exe_sha}")

    dat2_path = game_dir / "ARMY__02.DAT"
    dat2 = dat2_path.read_bytes()
    dat2_sha = hashlib.sha256(dat2).hexdigest()

    objs = read_le_objects(exe, INNER_MZ)[1]
    le1 = objs[0]["payload"]
    le3 = bytearray(objs[2]["payload"])

    # Relocate message table handler pointers in LE:3 (0x0EFB + mtype*0x13 + 8) by +BASE,
    # matching the WATCOM LE loader fixup without touching any LE:1 instruction byte.
    msg3_handler_raw = struct.unpack_from("<I", le3, MSG_TABLE + 3 * MSG_STRIDE + 8)[0]
    msg3_ttl = struct.unpack_from("<I", le3, MSG_TABLE + 3 * MSG_STRIDE + 0x0C)[0]
    if msg3_handler_raw != 0xF250:
        raise ValueError(f"Expected msg 3 handler 0xF250, got 0x{msg3_handler_raw:X}")
    for mtype in range(20):
        off = MSG_TABLE + mtype * MSG_STRIDE + 8
        h = struct.unpack_from("<I", le3, off)[0]
        if h:
            struct.pack_into("<I", le3, off, BASE + h)

    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0, 0x160000)
    cpu.mem_write(0, bytes(le3))
    cpu.mem_write(BASE, le1)
    # Load ARMY__02.DAT templates (starting at byte 2) into DAT_ARMY2_BASE
    tpl_size = struct.unpack_from("<H", dat2, 0)[0]
    cpu.mem_write(DAT_ARMY2_BASE, dat2[2:2 + tpl_size])

    meta = {
        "NORWIND.EXE": exe_sha,
        "ARMY__02.DAT": dat2_sha,
        "msg3_handler": f"0x{msg3_handler_raw:04X}",
        "msg3_ttl": msg3_ttl,
    }
    return cpu, dat2[2:2 + tpl_size], meta


def _reset_world(cpu: Any, participant_count: int = 4, clock: int = 1000) -> None:
    # Clear dynamic regions
    cpu.mem_write(OBJ_POOL, b"\x00" * 0x1000)
    cpu.mem_write(OCC_BASE, b"\x00" * (3 * MAP_W * MAP_H * 4))
    cpu.mem_write(MAP_TILES, b"\x00" * (MAP_W * MAP_H * 4))
    cpu.mem_write(TERRAIN_PROPS, b"\x00" * 256)  # tile 0 -> terrain class 0 (plain grass)

    # Core globals used by D895 / D85E / D7B1 / D157 / EDD5 / F250 / EEBB
    cpu.mem_write(0x6AA, struct.pack("<I", OBJ_POOL))
    cpu.mem_write(0x6C6, bytes([participant_count]))
    # Army 2 table slot: 0x6CA + 2*0x56 = 0x776; +4 = 0x77A (0x6CE + 2*0x56)
    cpu.mem_write(0x6CE + 2 * 0x56, struct.pack("<I", DAT_ARMY2_BASE))
    cpu.mem_write(0x18CE, struct.pack("<I", OCC_BASE))
    cpu.mem_write(0x18DE, struct.pack("<I", MAP_W))
    cpu.mem_write(0x18E2, struct.pack("<I", MAP_H))
    cpu.mem_write(0x18EE, struct.pack("<I", MAP_TILES))
    cpu.mem_write(0x18FE, struct.pack("<I", TERRAIN_PROPS))
    cpu.mem_write(0x1CA9, struct.pack("<I", clock))

    # Initialize participants: clear +0..+F4, set all 8 queue slots to 0xFF
    for p in range(participant_count):
        p_addr = PART_BASE + p * PART_STRIDE
        cpu.mem_write(p_addr, b"\x00" * PART_STRIDE)
        for s in range(QUEUE_SLOTS):
            cpu.mem_write(p_addr + QUEUE_OFF + s * QUEUE_STRIDE, bytes([0xFF]))


def _set_hostile(cpu: Any, owner: int, mask: int) -> None:
    cpu.mem_write(PART_BASE + owner * PART_STRIDE + HOSTILE_OFF, struct.pack("<I", mask))


def _set_relation(cpu: Any, a: int, b: int, val: int) -> None:
    cpu.mem_write(PART_BASE + a * PART_STRIDE + REL_OFF + b, bytes([val]))


def _put_queue_slot(cpu: Any, owner: int, slot: int, mtype: int, other: int, time_val: int, deadline: int, param: int) -> None:
    addr = PART_BASE + owner * PART_STRIDE + QUEUE_OFF + slot * QUEUE_STRIDE
    raw = struct.pack("<BIIB I".replace(" ", ""), mtype, time_val, deadline, other, param)
    cpu.mem_write(addr, raw)


def _place_unit(cpu: Any, rel_off: int, owner: int, cell_x: int, cell_y: int, hp: int = 50, vis_mask: int = 0xFF) -> int:
    """Place a 0x40-byte ARMY__02 template 0 unit in OBJ_POOL + rel_off and plane 0 occupancy."""
    addr = OBJ_POOL + rel_off
    rec = bytearray(0x40)
    rec[0] = 2  # army 2
    rec[3] = owner
    struct.pack_into("<I", rec, 4, cell_x * 32 + 16)
    struct.pack_into("<I", rec, 8, cell_y * 32 + 16)
    rec[0x0D] = 1  # ground layer 1 (matches ARMY__02 template 0 +74=0x02)
    rec[0x0E] = TEMPLATE_IDX
    rec[0x19] = hp
    rec[0x20] = vis_mask
    cpu.mem_write(addr, bytes(rec))
    cell_idx = cell_y * MAP_W + cell_x
    cpu.mem_write(OCC_BASE + cell_idx * 4, struct.pack("<I", rel_off))
    return addr


def _read_relations(cpu: Any, count: int = 4) -> list[list[int]]:
    out = []
    for p in range(count):
        raw = cpu.mem_read(PART_BASE + p * PART_STRIDE + REL_OFF, count)
        out.append(list(raw))
    return out


def _read_queues(cpu: Any, count: int = 4) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for p in range(count):
        slots = []
        for s in range(QUEUE_SLOTS):
            raw = bytes(cpu.mem_read(PART_BASE + p * PART_STRIDE + QUEUE_OFF + s * QUEUE_STRIDE, QUEUE_STRIDE))
            if raw[0] != 0xFF:
                t, dl = struct.unpack_from("<II", raw, 1)
                param = struct.unpack_from("<I", raw, 10)[0]
                slots.append({
                    "slot": s,
                    "type": raw[0],
                    "other": raw[9],
                    "time": t,
                    "deadline": dl,
                    "param": param,
                    "param_hex": f"0x{param:08X}",
                })
        out[str(p)] = slots
    return out


def _call_d895(cpu: Any, searcher_addr: int, moving: int = 0) -> dict[str, Any]:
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

    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    cpu.reg_write(UC_X86_REG_ESI, searcher_addr)
    cpu.reg_write(UC_X86_REG_EAX, moving)
    cpu.reg_write(UC_X86_REG_EBX, 0)
    cpu.reg_write(UC_X86_REG_ECX, 0)
    cpu.reg_write(UC_X86_REG_EDX, 0)
    cpu.reg_write(UC_X86_REG_EDI, 0)

    cpu.emu_start(BASE + 0xD895, STOP, count=20000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != STACK_TOP + 4:
        raise RuntimeError(f"D895 did not return cleanly: EIP=0x{cpu.reg_read(UC_X86_REG_EIP):X}")

    edi = cpu.reg_read(UC_X86_REG_EDI)
    eax = cpu.reg_read(UC_X86_REG_EAX)
    ebx = cpu.reg_read(UC_X86_REG_EBX)
    eflags = cpu.reg_read(UC_X86_REG_EFLAGS)
    return {
        "edi": edi,
        "target_rel": (edi - OBJ_POOL) if edi >= OBJ_POOL else 0,
        "enemies": eax,
        "others": ebx,
        "zf": bool(eflags & 0x40),
    }


def _call_eebb(cpu: Any, tick: int, clock: int) -> None:
    from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP

    cpu.mem_write(0x19E9, bytes([tick & 0xFF]))
    cpu.mem_write(0x1CA9, struct.pack("<I", clock))
    cpu.mem_write(STACK_TOP, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    cpu.emu_start(BASE + 0xEEBB, STOP, count=5000)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != STACK_TOP + 4:
        raise RuntimeError(f"EEBB did not return cleanly: EIP=0x{cpu.reg_read(UC_X86_REG_EIP):X}")


def run_unicorn_scenarios(game_dir: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    cpu, _tpl, meta = _make_cpu(game_dir)
    scenarios: list[dict[str, Any]] = []

    # Scenario 1: D895 before contact -> skips enemy, EDD5 -> F250 -> EDD5 sets mutual contact
    _reset_world(cpu, participant_count=4, clock=1000)
    _set_hostile(cpu, 0, (1 << 1) | (1 << 2))
    _set_hostile(cpu, 1, 1 << 0)
    _set_hostile(cpu, 2, 1 << 0)
    u0 = _place_unit(cpu, 0x40, owner=0, cell_x=5, cell_y=5)
    u1 = _place_unit(cpu, 0x80, owner=1, cell_x=7, cell_y=5)
    res1 = _call_d895(cpu, u0, moving=0)
    assert res1["target_rel"] == 0 and res1["zf"] is True and res1["enemies"] == 0
    rel1 = _read_relations(cpu)
    q1 = _read_queues(cpu)
    assert rel1[0][1] == 1 and rel1[1][0] == 1
    assert len(q1["0"]) == 1 and q1["0"][0]["type"] == 3 and q1["0"][0]["other"] == 0
    assert len(q1["1"]) == 1 and q1["1"][0]["type"] == 3 and q1["1"][0]["other"] == 1
    scenarios.append({
        "id": "d895_first_contact_skips_and_sets_mutual",
        "title": "D895 без контакта: пропускает врага, но EDD5 → F250 → EDD5 ставит взаимный контакт",
        "clock": 1000,
        "result": res1,
        "relations": rel1,
        "queues": q1,
    })

    # Scenario 2: D895 immediately after contact -> finds enemy u1 (0x80), no new message
    res2 = _call_d895(cpu, u0, moving=0)
    assert res2["target_rel"] == 0x80 and res2["zf"] is False and res2["enemies"] == 1
    rel2 = _read_relations(cpu)
    q2 = _read_queues(cpu)
    assert q2 == q1
    scenarios.append({
        "id": "d895_after_contact_finds_enemy",
        "title": "Повторный D895 после контакта: находит врага (0x80) и не добавляет сообщений",
        "clock": 1000,
        "result": res2,
        "relations": rel2,
        "queues": q2,
    })

    # Scenario 3: While msg 3 (Other=0) is still in Queue[0], owner 0 sees uncontacted hostile owner 2 ->
    # EE69 rejects second msg 3 with same Other=0, so F250 is NOT called and Relations[0][2] stays 0!
    # Remove u1 from occupancy so only u2 is in sight
    cpu.mem_write(OCC_BASE + (5 * MAP_W + 7) * 4, struct.pack("<I", 0))
    u2 = _place_unit(cpu, 0xC0, owner=2, cell_x=6, cell_y=5)
    res3 = _call_d895(cpu, u0, moving=0)
    rel3 = _read_relations(cpu)
    q3 = _read_queues(cpu)
    assert res3["target_rel"] == 0 and res3["zf"] is True and res3["enemies"] == 0
    assert rel3[0][2] == 0 and rel3[2][0] == 0
    assert len(q3["0"]) == 1 and len(q3["2"]) == 0
    scenarios.append({
        "id": "edd5_rejects_second_msg3_blocks_third_party",
        "title": "EDD5/EE69 с незакрытым msg 3 (Other=0): отклоняет контакт с участником 2 (Relations[0,2] остаётся 0)",
        "clock": 1000,
        "result": res3,
        "relations": rel3,
        "queues": q3,
    })

    # Scenario 4: EEBB at clock=1512 (T+512) & tick=0x11 expires msg 3 -> next D895 contacts owner 2,
    # and the call after that acquires u2 (0xC0)!
    _call_eebb(cpu, tick=0x11, clock=1512)
    q4_after_eebb = _read_queues(cpu)
    assert len(q4_after_eebb["0"]) == 0 and len(q4_after_eebb["1"]) == 0
    res4_contact = _call_d895(cpu, u0, moving=0)
    rel4 = _read_relations(cpu)
    q4_contact = _read_queues(cpu)
    assert res4_contact["target_rel"] == 0 and res4_contact["zf"] is True
    assert rel4[0][2] == 1 and rel4[2][0] == 1
    assert len(q4_contact["0"]) == 1 and q4_contact["0"][0]["param"] == ((2 << 16) | (5 << 8) | 6)
    assert len(q4_contact["2"]) == 1 and q4_contact["2"][0]["param"] == ((0 << 16) | (5 << 8) | 6)
    res4_found = _call_d895(cpu, u0, moving=0)
    assert res4_found["target_rel"] == 0xC0 and res4_found["zf"] is False and res4_found["enemies"] == 1
    scenarios.append({
        "id": "eebb_expires_msg3_then_third_party_succeeds",
        "title": "EEBB (tick=0x11, clock=1512) очищает истёкший msg 3 → D895 устанавливает контакт с участником 2 и затем находит 0xC0",
        "clock": 1512,
        "queues_after_eebb": q4_after_eebb,
        "contact_call": res4_contact,
        "followup_call": res4_found,
        "relations": rel4,
        "queues": q4_contact,
    })

    # Scenario 5: Asymmetric busy queue on receiver -> F250 sets Relations[0,1]=1, recursive EDD5 on Queue[1]
    # is rejected by EE69 because Queue[1] already holds (Type=3, Other=1) -> one-way contact!
    _reset_world(cpu, participant_count=4, clock=2000)
    _set_hostile(cpu, 0, 1 << 1)
    _set_hostile(cpu, 1, 1 << 0)
    _put_queue_slot(cpu, owner=1, slot=0, mtype=3, other=1, time_val=1900, deadline=2412, param=0x00020505)
    u0 = _place_unit(cpu, 0x40, owner=0, cell_x=5, cell_y=5)
    _place_unit(cpu, 0x80, owner=1, cell_x=7, cell_y=5)
    res5 = _call_d895(cpu, u0, moving=0)
    rel5 = _read_relations(cpu)
    q5 = _read_queues(cpu)
    assert res5["target_rel"] == 0 and res5["zf"] is True
    assert rel5[0][1] == 1 and rel5[1][0] == 0
    assert len(q5["0"]) == 1 and len(q5["1"]) == 1 and q5["1"][0]["param"] == 0x00020505
    scenarios.append({
        "id": "f250_recursive_edd5_blocked_gives_one_way_contact",
        "title": "Односторонний контакт: в очереди получателя 1 уже лежит msg 3 (Other=1) → Relations[0,1]=1, Relations[1,0]=0",
        "clock": 2000,
        "result": res5,
        "relations": rel5,
        "queues": q5,
    })

    return scenarios, meta


def scan_manual_contacts(repo: Path = REPO) -> dict[str, Any]:
    """Dynamically scan tests/*.cs and scripts/*.cs for manual Relations/Contact overrides and EEBB wiring."""
    manual_tests: list[dict[str, str]] = []
    for p in sorted((repo / "tests").glob("*.cs")):
        rel = p.relative_to(repo).as_posix()
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if re.search(r"Diplomacy\.Relations\[[^\]]+\]\s*=\s*1\b", s):
                manual_tests.append({"file": rel, "kind": "manual_relations_1", "snippet": s[:140]})
            elif re.search(r"public\s+bool\s+Contact\(byte\s+\w+\)\s*=>\s*true\b", s):
                manual_tests.append({"file": rel, "kind": "mock_contact_true", "snippet": s[:140]})

    skirmish_cs = (repo / "scripts/Skirmish.cs").read_text(encoding="utf-8", errors="replace")
    skirmish_neutral_init = bool(
        re.search(r"Diplomacy\.Relations\[p,\s*count\s*-\s*1\]\s*=\s*1", skirmish_cs)
    )
    skirmish_calls_eebb = False
    for p in sorted((repo / "scripts").glob("Skirmish*.cs")):
        txt = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"\bFEEBB\b|ExpireQueue|Deadline\s*<=\s*Diplomacy\.Time.*0xff", txt):
            skirmish_calls_eebb = True

    return {
        "manual_test_overrides": manual_tests,
        "skirmish_neutral_init_26dd": skirmish_neutral_init,
        "skirmish_expires_queue_eebb": skirmish_calls_eebb,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    meta = payload["meta"]
    scenarios = payload["scenarios"]
    cs_scan = payload["cs_scan"]

    lines: list[str] = [
        "# G45: Поиск цели `D895`, первый контакт `F250` и дедупликация очереди `EDD5`/`EE69`",
        "",
        "Документ и фикстура [`tests/fixtures/contact-f250-oracle.json`](../tests/fixtures/contact-f250-oracle.json)",
        "сгенерированы инструментом [`tools/contact_f250_oracle.py`](../tools/contact_f250_oracle.py) на непатченном",
        "`NORWIND.EXE` (`LE:1` + `LE:3`) и реальном `ARMY__02.DAT` в Unicorn.",
        "",
        "## 1. Порядок установления контактов в оригинале (`NORWIND.EXE`)",
        "",
        "### 1.1. Инициализация при загрузке миссии (`LE:1 0x26DD`)",
        "",
        "- `26C6..26D4`: для каждого участника очищаются все 8 слотов очереди сообщений (`participant + 0x34`, шаг `0x0E`, байт `+0 = 0xFF`).",
        "- `26D6..26E4`: для каждого участника `p` ставится контакт с последним/нейтральным слотом `[0x1971] = N - 1`: `participant[p][+0xB9 + [0x1971]] = 1`. Остальные значения `Relations[p, q]` берутся из сценария (`SCN +0x3A + q`). В порте это воспроизводит `Skirmish.InitializeDiplomacy`.",
        "",
        "### 1.2. Кто и когда вызывает `F250`",
        "",
        "Прямых `call 0xF250` в `LE:1` и `WRK` нет. `F250` записана в таблице типов сообщений `DS:0x0EFB` (`LE:3`, шаг `0x13`)",
        f"в слоте **типа 3** (`DS:0x0F34`: обработчик `+8 = {meta['msg3_handler']}`, срок жизни `+0x0C = {meta['msg3_ttl']}` тактов / `0x{meta['msg3_ttl']:X}`).",
        "Вызов `EDD5` (`EE2A: call dword ptr [esi + 8]`) с `AL = 3` происходит ровно из **двух** мест всего бинаря:",
        "",
        "1. **`LE:1 0xD997` (внутри `D895` = `FS:17B`, поиск цели):**",
        "   - На каждом кандидате `EDI` из `D7B1` (`D95E..D99D`), после проверки видимости (`EDI[+20] & (1 << owner)`) и жизни (`EDI[+19] > DAT[+46]`), проверяется `participant[owner][+0xB9 + their] == 0` (`D964`).",
        "   - Если контакта нет и у цели сброшен флаг `DAT[+40] & 0x20` (`D96E`), формируется `EBP = (their << 16) | ((y >> 5) << 8) | (x >> 5)`, задаются `AL = 3`, **`AH = owner`** (`D994: mov ah, bl`), `BL = owner`, `BH = their`, вызывается `EDD5` (`D997`), и затем `D99D: jmp 0xDA21` **пропускает** этого кандидата на текущем вызове `D895`.",
        "2. **`LE:1 0xF285` (рекурсивно из самой `F250`):**",
        "   - `F25A`: записывает `Relations[BL, BH] = 1` (`DS:[0xF5 * BL + BH + 0xA33] = 1`).",
        "   - `F26C`: проверяет `Relations[BH, BL] == 0`. Если обратного контакта ещё нет — меняет `BH ↔ BL`, ставит `AL = 3`, **`AH = new_BL`**, перепаковывает `EBP = (old_BL << 16) | word[EDI + 0x0A]` и рекурсивно вызывает `EDD5` (`F285`), чтобы вторая сторона тоже получила сообщение 3 и `Relations[BH, BL] = 1`.",
        "",
        "Другие записи в `+0xB9`/`0xA33` в `LE:1` (`10E75` перенос регионов кампании и `23A7B`/`23A8B` = `23A6E` объявление войны/мира/союза) `F250` не вызывают.",
        "",
        "### 1.3. Блокировка повторного сообщения 3 в `EDD5`/`EE69` и очистка в `EEBB`",
        "",
        "- `EDD5` первой инструкцией вызывает `EE69` (`EDDA: jne 0xEDFA`), которая ищет в 8 слотах очереди `BL` запись с `(slot[0] == AL) && (slot[9] == AH)`. Для сообщения 3 оба вызова (`D997` и `F285`) передают **`AH = BL`** (собственный слот владельца очереди, а не `their`!).",
        "- Пока в очереди `owner` висит неочищенное сообщение `(Type=3, Other=owner)`, **любое** повторное `EDD5(AL=3, AH=owner, BL=owner, BH=any)` отклоняется (`AL = 0xFF`) **до вызова `F250`**. Из-за этого:",
        "  - `owner` не может установить контакт с третьим участником `C` до истечения/очистки предыдущего сообщения 3;",
        "  - если при встрече `A` и `B` очередь `A` пуста, а у `B` уже лежит `(Type=3, Other=B)`, то `F250` ставит `Relations[A, B] = 1`, но рекурсивный `EDD5` в очередь `B` отклоняется, оставляя **односторонний контакт** (`Relations[A, B] = 1`, `Relations[B, A] = 0`).",
        "- В оригинале истёкшие сообщения чистит `LE:1 0xEEBB` (вызывается из шага мира `0xD401` каждые 32 такта при `([0x19E9] + 0x0F) & 0x1F == 0`: если `slot.Deadline <= [0x1CA9]`, то `slot[0] = 0xFF`).",
        f"- **Критическая находка в порте:** `OriginalUnitActions.FEEBB` уже перенесён в `scripts/OriginalUnitActions.cs`, но в `scripts/Skirmish*.cs` очистка очереди по `Deadline` сейчас **{'вызывается' if cs_scan['skirmish_expires_queue_eebb'] else 'НЕ вызывается'}** — из-за этого в живой схватке после первого контакта сообщение `(Type=3, Other=owner)` остаётся в `Diplomacy.Queue` навсегда (до войны/`EEFA`) и блокирует последующие первые контакты `owner` с другими участниками!",
        "",
        "## 2. Сценарии оракула Unicorn (непатченный `NORWIND.EXE`)",
        "",
        "| № | Сценарий | `clock` | `D895` (`target_rel`, `ZF`, `enemies`) | `Relations` после | Очереди `msg 3` после |",
        "|---:|---|---:|---|---|---|",
    ]

    for idx, sc in enumerate(scenarios, 1):
        rel = sc["relations"]
        rel_str = f"`0→1:{rel[0][1]}, 1→0:{rel[1][0]}, 0→2:{rel[0][2]}, 2→0:{rel[2][0]}`"
        q_parts = []
        for p in ("0", "1", "2"):
            for s in sc["queues"].get(p, []):
                q_parts.append(f"Q[{p}][{s['slot']}]:t={s['type']},o={s['other']},p={s['param_hex']}")
        q_str = "; ".join(q_parts) if q_parts else "пусто"
        if "result" in sc:
            r = sc["result"]
            d_str = f"`0x{r['target_rel']:X}`, `ZF={int(r['zf'])}`, `EAX={r['enemies']}`"
        else:
            c1 = sc["contact_call"]
            c2 = sc["followup_call"]
            d_str = (
                f"1-й: `0x{c1['target_rel']:X}` (`ZF={int(c1['zf'])}`); "
                f"2-й: `0x{c2['target_rel']:X}` (`ZF={int(c2['zf'])}`, `EAX={c2['enemies']}`)"
            )
        lines.append(f"| {idx} | `{sc['id']}` — {sc['title']} | {sc['clock']} | {d_str} | {rel_str} | {q_str} |")

    lines.extend([
        "",
        "## 3. Какие проверки схватки и тесты сейчас ставят контакт вручную",
        "",
        "| Файл | Вид | Код в текущем дереве |",
        "|---|---|---|",
    ])
    for item in cs_scan["manual_test_overrides"]:
        snip = item["snippet"].replace("|", "\\|")
        lines.append(f"| `{item['file']}` | `{item['kind']}` | `{snip}` |")

    lines.extend([
        "",
        f"- В [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (`InitializeDiplomacy`): стартовый контакт всех участников с последним/нейтральным слотом (`Diplomacy.Relations[p, count - 1] = 1`, соответствует `LE:1 0x26DD`) — **{'найден' if cs_scan['skirmish_neutral_init_26dd'] else 'отсутствует'}**.",
        "",
        "## 4. Команды воспроизведения",
        "",
        "```bash",
        "python3 tools/contact_f250_oracle.py --game /tmp/game/Program_Executable_Files --write",
        "python3 tools/contact_f250_oracle.py --check",
        "python3 -m unittest tests/test_contact_f250_oracle.py",
        "```",
        "",
        "## Что сделать Claude",
        "",
        "1. **Подключить очистку истёкших сообщений очереди (`EEBB`) в тик схватки:**",
        "   - Файл: [`scripts/Skirmish.cs`](../scripts/Skirmish.cs) (основной тик `Advance`/`Step`, шаг каждые 32 такта при `((_globalTick + 0x0f) & 0x1f) == 0`, аналогично [`OriginalUnitActions.FEEBB`](../scripts/OriginalUnitActions.cs) / [`OriginalWorldStep.cs`](../scripts/OriginalWorldStep.cs)).",
        "   - Точное изменение: обновлять `Diplomacy.Time = (uint)(Elapsed * 72.8165)` и очищать все слоты `Diplomacy.Queue[p, s]` (`Type = 0xff`), у которых `Type != 0xff && Deadline <= Diplomacy.Time`, чтобы сообщение 3 (срок жизни `512` тиков `1CA9`) не блокировало `EDD5`/`EE69` на все последующие первые контакты с третьими участниками.",
        "   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` + новый C#-тест в `tests/` по 5 сценариям из `tests/fixtures/contact-f250-oracle.json`.",
        "2. **Постепенно перевести проверки схватки с ручного `Diplomacy.Relations[a, b] = 1` на естественный контакт через `D895 → EDD5 → F250` (где сценарий проверяет живой бой/встречу):**",
        "   - Файлы: [`tests/DialogChecks.cs`](../tests/DialogChecks.cs), [`tests/ShotTest.cs`](../tests/ShotTest.cs), [`tests/ContainerChecks.cs`](../tests/ContainerChecks.cs), [`tests/SiegeChecks.cs`](../tests/SiegeChecks.cs).",
        "   - Точное изменение: там, где проверяется встреча юнита игрока с магом/врагом, прогонять `D895`/`Advance` до контакта (или явно документировать в комментарии, что тест проверяет пост-контактную фазу); после подключения `EEBB` проверять и контакт с двумя разными участниками подряд.",
        "   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` и `python3 -m unittest tests/test_contact_f250_oracle.py`.",
        "",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=None, help="Path to Program_Executable_Files")
    parser.add_argument("--write", action="store_true", help="Write fixture and docs/contact.md")
    parser.add_argument("--check", action="store_true", help="Verify fixture and docs/contact.md")
    args = parser.parse_args(argv)

    if not args.write and not args.check:
        args.check = True

    game_dir = args.game
    if game_dir is None and args.write and DEFAULT_GAME.exists():
        game_dir = DEFAULT_GAME

    if game_dir is not None:
        scenarios, meta = run_unicorn_scenarios(game_dir)
    else:
        if not FIXTURE_PATH.exists():
            print(f"Missing {FIXTURE_PATH}; pass --game to generate.", file=sys.stderr)
            return 2
        prev = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        scenarios = prev["scenarios"]
        meta = prev["meta"]

    payload = {
        "tool": "tools/contact_f250_oracle.py",
        "task": "G45",
        "meta": meta,
        "scenarios": scenarios,
        "cs_scan": scan_manual_contacts(REPO),
    }
    fixture_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    md = render_markdown(payload)

    if args.write:
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(fixture_text, encoding="utf-8")
        DOC_PATH.write_text(md, encoding="utf-8")
        print(
            f"Wrote {FIXTURE_PATH.relative_to(REPO)} and {DOC_PATH.relative_to(REPO)} "
            f"({len(scenarios)} Unicorn scenarios, {len(payload['cs_scan']['manual_test_overrides'])} manual test overrides)"
        )
        return 0

    errors = []
    if not FIXTURE_PATH.exists() or FIXTURE_PATH.read_text(encoding="utf-8") != fixture_text:
        errors.append(f"Fixture out of date: {FIXTURE_PATH}")
    if not DOC_PATH.exists() or DOC_PATH.read_text(encoding="utf-8") != md:
        errors.append(f"Report out of date: {DOC_PATH}")
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    print(f"OK: {DOC_PATH.relative_to(REPO)} up to date ({len(scenarios)} scenarios)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
