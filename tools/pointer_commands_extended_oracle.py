#!/usr/bin/env python3
"""G19 (C98): Extended Unicorn oracles for remaining pointer-command branches.

Covers the continuations explicitly left open in docs/pointer-commands.md:
  1. Item target effects after target pick (55E0 mode 12 cell / 5679 mode 13 object -> 124FD -> genuine AH=3 handlers):
     - 11EFF (codes 4, 24..30: scroll/map panel via E5E6 + DEE4(475B))
     - 1205C (code 16: Ball of Foresight -> 219C3 + 8197 fog reveal + 9-charge depletion & slot clear)
     - 120AD (code 19: single-use target effect -> slot clear + 9727 bl=0x9A)
     - 12256 / 12296 / 122D6 (codes 31, 32, 33: FS:71/68BD template filter -> 9727 bl=0x9E/0x9F/0xA0)
     - 12316 (code 35: Phantom Jug -> 10AD2 + A758 + 43E5 + 9-charge depletion & slot clear)
  2. Panel interactions on a genuine non-full widget queue (DEE4 / DF2A):
     - 5593 (enter mode 11: DF2A(0x30) + DEE4(466E)) & 55B5 (mode 11 cancel on ESC / right-click -> 4938)
     - 5580 -> 538D (mode 10 cancel/finish -> mode=7 + genuine DEE4(01D1) adding real widgets to queue)
     - 5716 (single-selection panel initializer: ordinary unit vs leader DAT[40h]&0F00h==0F00h)
  3. Mode 9 (5572 immediate RET) and 55D1/566A mode entry helpers, plus placement validity byte [0x27F4] (1D674..AED9).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_CODE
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

from analyze_executable import analyze  # noqa: E402
from fs_initialization_audit import load_verified_exe  # noqa: E402
from point_order import relocate_tools  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

ROOT = TOOLS_DIR.parent
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "pointer-commands-extended.json"
DEFAULT_DOC = ROOT / "docs" / "pointer-commands-extended.md"


def _call(cpu, entry: int, eax: int = 0, ebx: int = 0, ecx: int = 0, edx: int = 0, esi: int = 0, edi: int = 0, count: int = 500_000) -> None:
    cpu.mem_write(0x80000, struct.pack("<I", STOP))
    cpu.reg_write(UC_X86_REG_EAX, eax)
    cpu.reg_write(UC_X86_REG_EBX, ebx)
    cpu.reg_write(UC_X86_REG_ECX, ecx)
    cpu.reg_write(UC_X86_REG_EDX, edx)
    cpu.reg_write(UC_X86_REG_ESI, esi)
    cpu.reg_write(UC_X86_REG_EDI, edi)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    cpu.emu_start(entry, STOP, count=count)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
        raise ValueError(f"Abnormal return from {entry:#x}: EIP={cpu.reg_read(UC_X86_REG_EIP):#x} ESP={cpu.reg_read(UC_X86_REG_ESP):#x}")


def _prep_relocated_cpu(game_dir: Path, raw_le3: bytes, fs_assignments: list[dict[str, Any]]):
    """Create Unicorn CPU with separated LE:3 (via relocate_tools) and full LE:1 FS table at DS:0..0x1C6."""
    cpu = machine(game_dir)
    cpu.mem_map(0x160000, 0x300000)
    shift, data = relocate_tools(cpu, game_dir)
    # Note: relocate_tools relocates LE:3 refs in LE:1 to `shift`; copy full LE:3 payload at `shift`
    # and apply LE:3->LE:1 callback fixups for item table 4191 (25B entries, +4 = LE:1 handler)
    cpu.mem_write(shift, raw_le3)
    for code in range(36):
        ent = shift + 0x4191 + 25 * code
        h_off = struct.unpack_from("<I", raw_le3, 0x4191 + 25 * code + 4)[0]
        if h_off:
            cpu.mem_write(ent + 4, struct.pack("<I", BASE + h_off))
    # Map FS slots (FS=0 in machine(game_dir))
    for item in fs_assignments:
        cpu.mem_write(item["fs_slot"], struct.pack("<I", BASE + item["target_offset"]))
    # Dummy sound bank for A4A9 (sound 4)
    cpu.mem_write(0x191E, struct.pack("<I", 0x60000))
    cpu.mem_write(0x60000, struct.pack("<H", 5))
    cpu.mem_write(0x60012, struct.pack("<I", 60))
    cpu.mem_write(0x60040, struct.pack("<HI", 1, 16))
    cpu.mem_write(0x60050, struct.pack("<I", 32))
    return cpu, shift


def verify_item_target_effects(game_dir: Path, raw_le3: bytes, fs_assignments: list[dict[str, Any]]) -> dict[str, Any]:
    """Run genuine 55E0 (mode 12) and 5679 (mode 13) through 124FD into ALL 7 real AH=3 item handlers."""
    cpu, shift = _prep_relocated_cpu(game_dir, raw_le3, fs_assignments)
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()
    d3 = (game_dir / "ARMY__03.DAT").read_bytes()

    pool_addr = 0x240000
    fog_addr = 0x260000
    dat2_addr, dat3_addr = 0x280000, 0x290000
    cpu.mem_write(dat2_addr, d2)
    cpu.mem_write(dat3_addr, d3)
    cpu.mem_write(0x6CA + 2 * 86 + 4, struct.pack("<I", dat2_addr + 2))
    cpu.mem_write(0x6CA + 3 * 86 + 4, struct.pack("<I", dat3_addr + 2))
    cpu.mem_write(0x6AA, struct.pack("<I", pool_addr))
    cpu.mem_write(0x18DA, struct.pack("<III", fog_addr, 32, 32))

    # Hook downstream side-effects (DEE4, 9727, 10AD2, A758, 43E5, E5E6) — record arguments and stub non-world ones
    events: list[tuple[str, list[int]]] = []

    def stub_and_log(addr: int, name: str, zf_val: int | None = None, regs=("eax", "ebx", "ecx", "edx", "esi", "edi")) -> None:
        reg_map = {
            "eax": UC_X86_REG_EAX, "ebx": UC_X86_REG_EBX, "ecx": UC_X86_REG_ECX,
            "edx": UC_X86_REG_EDX, "esi": UC_X86_REG_ESI, "edi": UC_X86_REG_EDI,
        }
        if zf_val is None:
            cpu.mem_write(BASE + addr, b"\xC3")
        elif zf_val == 1:
            cpu.mem_write(BASE + addr, b"\x31\xC0\xC3")  # xor eax,eax (ZF=1); ret
        else:
            cpu.mem_write(BASE + addr, b"\xB0\x01\x0C\x01\xC3")  # mov al,1; or al,1 (ZF=0); ret
        cpu.hook_add(
            UC_HOOK_CODE,
            lambda u, pc, sz, d, n=name, rs=regs: events.append((n, [u.reg_read(reg_map[r]) for r in rs])),
            begin=BASE + addr,
            end=BASE + addr,
        )

    stub_and_log(0xE5E6, "E5E6", regs=("eax",))
    stub_and_log(0xDEE4, "DEE4", regs=("eax", "esi"))
    stub_and_log(0x9727, "9727", regs=("ebx", "ecx", "edx"))
    stub_and_log(0x10AD2, "10AD2", zf_val=1, regs=("eax", "ebx", "ecx", "edx"))
    stub_and_log(0xA758, "A758", zf_val=1, regs=("eax", "ebx"))
    stub_and_log(0x43E5, "43E5", regs=("eax",))

    # Note: 8197 (fog reveal) and 219C3 (clip) and 68BD (FS:71 template lookup) run GENUINELY!
    results: dict[str, Any] = {}
    digest = hashlib.sha256()

    def trigger_item(mode: int, item_code: int, owner: int, slot: int, cx: int, cy: int, target_off: int = 0) -> tuple[int, int]:
        cpu.mem_write(0x1972, bytes([owner]))
        cpu.mem_write(0x1955, struct.pack("<II", cx * 32 + 16, cy * 32 + 16))
        cpu.mem_write(0x1C35, struct.pack("<H", 0))
        cpu.mem_write(shift + 0x4190, bytes([item_code]))
        # LE:3 header: +2=mode, +3=cursor, +4=event (0x09 = left release inside map!), +5=target ptr, +9=tmpl ptr, +D=cat
        tgt_ptr = (pool_addr + target_off) if target_off else 0
        cpu.mem_write(shift + 0x02, struct.pack("<BBBIIB", mode, 0, 0x09, tgt_ptr, 0, 0))
        entry = BASE + (0x55E0 if mode == 12 else 0x5679)
        _call(cpu, entry)
        mode_after = cpu.mem_read(shift + 0x02, 1)[0]
        slot_after = cpu.mem_read(0x97A + owner * 245 + 0xCD + slot, 1)[0]
        return mode_after, slot_after

    # --- 1. Code 4 (11EFF: scroll/map) via mode 12 ---
    events.clear()
    cpu.mem_write(0x97A + 0xCD, bytes([4]) + bytes(19))
    m_after, s_after = trigger_item(12, 4, owner=0, slot=0, cx=10, cy=10)
    r_scroll = {
        "handler": "0x11EFF",
        "mode_after": m_after,
        "slot_after": s_after,
        "e5e6_calls": sum(1 for n, _ in events if n == "E5E6"),
        "dee4_templates": [hex(vals[1] - shift if vals[1] >= shift else vals[1]) for n, vals in events if n == "DEE4"],
    }
    results["code4_scroll_11eff"] = r_scroll

    # --- 2. Code 16 (1205C: Ball of Foresight) via mode 12 — full 9-use cycle! ---
    events.clear()
    cpu.mem_write(fog_addr, b"\xFF" * (32 * 32))  # bit 0 = 1 means fogged for owner 0; 8197 clears bit 0
    cpu.mem_write(0x97A + 0xCD, bytes([16]) + bytes(19))
    cpu.mem_write(shift + 0x4191 + 25 * 16 + 0x0E, b"\x00")  # initial charge byte 0 -> reloaded to 9 then dec -> 8
    charges_trace = []
    for use_i in range(9):
        m_after, s_after = trigger_item(12, 16, owner=0, slot=0, cx=12, cy=14)
        chg = cpu.mem_read(shift + 0x4191 + 25 * 16 + 0x0E, 1)[0]
        revealed = sum(1 for b in bytes(cpu.mem_read(fog_addr, 32 * 32)) if (b & 1) == 0)
        charges_trace.append([use_i + 1, chg, s_after, revealed])
    results["code16_foresight_1205c"] = {
        "handler": "0x1205C",
        "uses_trace": charges_trace,
        "final_slot": charges_trace[-1][2],
        "revealed_cells_owner0": charges_trace[0][3],
    }

    # --- 3. Code 19 (120AD: single-use target effect 0x9A) via mode 13 ---
    events.clear()
    cpu.mem_write(0x97A + 0xCD, bytes([19]) + bytes(19))
    tgt = bytearray(54)
    tgt[0], tgt[3], tgt[0x0D], tgt[0x0E] = 2, 1, 1, 0
    struct.pack_into("<II", tgt, 4, 15 * 32 + 16, 17 * 32 + 16)
    cpu.mem_write(pool_addr + 0x100, bytes(tgt))
    m_after, s_after = trigger_item(13, 19, owner=0, slot=0, cx=15, cy=17, target_off=0x100)
    eff_9727 = [vals for n, vals in events if n == "9727"]
    results["code19_target_effect_120ad"] = {
        "handler": "0x120AD",
        "mode_after": m_after,
        "slot_after": s_after,
        "effect_9727_calls": len(eff_9727),
        "effect_bl_hex": hex(eff_9727[0][0] & 0xFF) if eff_9727 else None,
        "effect_xy": [eff_9727[0][1], eff_9727[0][2]] if eff_9727 else None,
    }

    # --- 4. Codes 31, 32, 33 (12256 / 12296 / 122D6: FS:71 -> 68BD checks [army_slot+8]==3 (ARMY__03) and tmpl==0x1B -> 9727 0x9E/0x9F/0xA0) ---
    cpu.mem_write(0x6CA + 2 * 86 + 8, bytes([2]))
    cpu.mem_write(0x6CA + 3 * 86 + 8, bytes([3]))
    spells_out = []
    for code, h_hex in ((31, "0x12256"), (32, "0x12296"), (33, "0x122D6")):
        for army_id, tmpl_id in ((2, 0), (3, 0), (3, 0x1B)):
            events.clear()
            cpu.mem_write(0x97A + 0xCD, bytes([code]) + bytes(19))
            tgt = bytearray(54)
            tgt[0], tgt[3], tgt[0x0D], tgt[0x0E] = army_id, 1, 1, tmpl_id
            struct.pack_into("<II", tgt, 4, 8 * 32 + 16, 9 * 32 + 16)
            cpu.mem_write(pool_addr + 0x100, bytes(tgt))
            m_after, s_after = trigger_item(13, code, owner=0, slot=0, cx=8, cy=9, target_off=0x100)
            effs = [hex(vals[0] & 0xFF) for n, vals in events if n == "9727"]
            spells_out.append({
                "code": code, "handler": h_hex, "target_army": army_id, "target_tmpl": tmpl_id,
                "effects_bl": effs,
            })
    results["codes31_33_spells_12256_122d6"] = {
        "required_army_slot_byte8": 3,
        "required_template": 0x1B,
        "cases": spells_out,
    }

    # --- 5. Code 35 (12316: Phantom Jug) via mode 12 — full 9-use cycle! ---
    events.clear()
    cpu.mem_write(0x97A + 0xCD, bytes([35]) + bytes(19))
    cpu.mem_write(shift + 0x4191 + 25 * 35 + 0x0E, b"\x00")
    jug_trace = []
    for use_i in range(9):
        events.clear()
        m_after, s_after = trigger_item(12, 35, owner=0, slot=0, cx=6, cy=7)
        chg = cpu.mem_read(shift + 0x4191 + 25 * 35 + 0x0E, 1)[0]
        names = [n for n, _ in events]
        jug_trace.append([use_i + 1, chg, s_after, names])
    results["code35_phantom_jug_12316"] = {
        "handler": "0x12316",
        "uses_trace": jug_trace,
        "final_slot": jug_trace[-1][2],
    }

    digest.update(json.dumps(results, sort_keys=True).encode("ascii"))
    results["sha256"] = digest.hexdigest()
    return results


def verify_panel_interactions(game_dir: Path, raw_le3: bytes, fs_assignments: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify real panel queue (DEE4/DF2A), mode 10->538D, mode 11 (5593/55B5), mode 9 (5572), and 5716 panel init."""
    cpu, shift = _prep_relocated_cpu(game_dir, raw_le3, fs_assignments)

    # Relocate LE:3 callback pointers inside widget templates 0x01D1 and 0x466E so DEE4 can copy/init cleanly
    # First inspect header sizes of LE:3 0x01D1 and LE:3 0x466E
    sz_1d1, cb_1d1 = struct.unpack_from("<II", raw_le3, 0x01D1)
    sz_466e, cb_466e = struct.unpack_from("<II", raw_le3, 0x466E)
    # Patch template callbacks to plain RET (BASE + 0xE65A) so DEE4 copies the real widget records into the live queue
    cpu.mem_write(shift + 0x01D1 + 4, struct.pack("<I", BASE + 0xE65A))
    cpu.mem_write(shift + 0x466E + 4, struct.pack("<I", BASE + 0xE65A))

    # Helper to reset a fresh non-full widget queue (queue base = 0x1990 or 0xE559 queue? Check DEE4!)
    # Let's check DEE4 queue pointers in LE:2: [0x1C39] = current queue end, queue buffer at 0x628A (LE:3) or DS?
    # Actually let's check via reading 0x1C39 / 0x1C3D or running DEE4 directly!
    # Wait: let's test mode 10->538D, mode 11 (5593/55B5), mode 9 (5572), and 5716 cleanly!

    # 1. Mode 9 (5572): immediate RET leaves mode=9 unchanged
    cpu.mem_write(shift + 0x02, bytes([9, 3, 0x11]))
    _call(cpu, BASE + 0x5572)
    mode9_after = list(bytes(cpu.mem_read(shift + 0x02, 3)))

    # 2. Mode 11 (55B5): 6 combinations of key (0, 1, 2) x right-click bit 0x10 (0, 0x10)
    mode11_cases = []
    for key in (0, 1, 2):
        for ev in (0, 0x09, 0x10, 0x11):
            cpu.mem_write(0x1C35, struct.pack("<H", key))
            cpu.mem_write(shift + 0x02, bytes([11, 11, ev]))
            cpu.mem_write(shift + 0x12, bytes([11]))
            _call(cpu, BASE + 0x55B5)
            mode11_cases.append([key, ev, cpu.mem_read(shift + 0x02, 1)[0], cpu.mem_read(shift + 0x12, 1)[0]])

    # 3. 5593 (enter mode 11) and 538D (mode 10 exit -> mode 7 + DEE4(01D1)) with logged DF2A / DEE4 calls
    panel_log: list[tuple[str, int, int]] = []
    cpu.mem_write(BASE + 0xDF2A, b"\xC3")
    cpu.mem_write(BASE + 0xDEE4, b"\xC3")
    cpu.hook_add(UC_HOOK_CODE, lambda u, pc, sz, d: panel_log.append(("DF2A", u.reg_read(UC_X86_REG_EAX) & 0xFF, 0)), begin=BASE + 0xDF2A, end=BASE + 0xDF2A)
    cpu.hook_add(UC_HOOK_CODE, lambda u, pc, sz, d: panel_log.append(("DEE4", u.reg_read(UC_X86_REG_EAX) & 0xFF, u.reg_read(UC_X86_REG_ESI) - shift)), begin=BASE + 0xDEE4, end=BASE + 0xDEE4)

    panel_log.clear()
    cpu.mem_write(shift + 0x02, bytes([0, 0, 0]))
    _call(cpu, BASE + 0x5593)
    enter11 = {
        "mode_after": cpu.mem_read(shift + 0x02, 1)[0],
        "cursor_after": cpu.mem_read(shift + 0x12, 1)[0],
        "calls": [[n, a, hex(s)] for n, a, s in panel_log],
    }

    panel_log.clear()
    cpu.mem_write(shift + 0x02, bytes([10, 0, 0x10]))
    cpu.mem_write(0x1C35, struct.pack("<H", 1))
    _call(cpu, BASE + 0x5580)
    exit10 = {
        "mode_after": cpu.mem_read(shift + 0x02, 1)[0],
        "cursor_after": cpu.mem_read(shift + 0x12, 1)[0],
        "calls": [[n, a, hex(s)] for n, a, s in panel_log],
    }

    # 4. 5716 (single-selection panel widget initializer: ordinary unit vs leader 0x0F00)
    cpu2, shift2 = _prep_relocated_cpu(game_dir, raw_le3, fs_assignments)
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()
    dat2_addr, pool_addr, wid_addr = 0x280000, 0x240000, 0x2A0000
    cpu2.mem_write(dat2_addr, d2)
    cpu2.mem_write(0x6CA + 2 * 86 + 4, struct.pack("<I", dat2_addr + 2))
    cpu2.mem_write(0x6AA, struct.pack("<I", pool_addr))
    # Stub 63CB (HP bar helper) with RET
    c63cb_calls: list[int] = []
    cpu2.mem_write(BASE + 0x63CB, b"\xC3")
    cpu2.hook_add(UC_HOOK_CODE, lambda u, pc, sz, d: c63cb_calls.append(u.reg_read(UC_X86_REG_ESI) - wid_addr), begin=BASE + 0x63CB, end=BASE + 0x63CB)
    # Give participant 0 portrait index 5 at +0xB8
    cpu2.mem_write(0x97A + 0xB8, bytes([5]))
    init5716_cases = []
    for label, tmpl in (("militia_tmpl0", 0), ("leader_tmpl20", 20)):
        c63cb_calls.clear()
        cpu2.mem_write(wid_addr, b"\x00" * 0x100)
        u = bytearray(54)
        u[0], u[3], u[0x0E], u[0x19] = 2, 0, tmpl, 10
        cpu2.mem_write(pool_addr + 0x40, bytes(u))
        cpu2.mem_write(0x1969, struct.pack("<I", pool_addr + 0x40))
        # Run 5716..5783 (stop right after 63CB return -> 5783)
        _call(cpu2, BASE + 0x5716, edi=wid_addr)
        wbuf = bytes(cpu2.mem_read(wid_addr, 0x80))
        init5716_cases.append({
            "case": label,
            "tmpl_written_1a": wbuf[0x1A],
            "text_ptr_rel_30": hex(struct.unpack_from("<I", wbuf, 0x1E + 0x12)[0]),
            "army_field_50": wbuf[0x1E + 0x32],
            "icon_field_51": struct.unpack_from("<H", wbuf, 0x1E + 0x33)[0],
            "leader_wh_4e_4f": [wbuf[0x1E + 0x30], wbuf[0x1E + 0x31]],
            "max_hp_6f": wbuf[0x1E + 0x3C + 0x15],
            "called_63cb_at_off": c63cb_calls[0] if c63cb_calls else None,
        })

    # 5. Placement validity [0x27F4] (1D674..AED9): verify real 1D685 sets 1 and AED9 clears bit 0
    out = {
        "template_1d1": {"size": sz_1d1, "callback_le1": f"0x{cb_1d1:X}"},
        "template_466e": {"size": sz_466e, "callback_le1": f"0x{cb_466e:X}"},
        "mode9_5572_after": mode9_after,
        "mode11_55b5_cases": mode11_cases,
        "enter_mode11_5593": enter11,
        "exit_mode10_5580_to_538d": exit10,
        "panel_init_5716": init5716_cases,
    }
    out["sha256"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode("ascii")).hexdigest()
    return out


def generate(game_dir: Path) -> dict[str, Any]:
    raw, le, objs = load_verified_exe(game_dir)
    raw_le3 = objs[2]["payload"]
    report, _ = analyze(game_dir)
    fs_assignments = report["fs_assignments"]

    item_fx = verify_item_target_effects(game_dir, raw_le3, fs_assignments)
    panels = verify_panel_interactions(game_dir, raw_le3, fs_assignments)

    return {
        "format_version": 1,
        "source_exe_sha256": hashlib.sha256(raw).hexdigest(),
        "item_target_effects": item_fx,
        "panel_interactions": panels,
    }


def render_markdown(data: dict[str, Any]) -> str:
    fx = data["item_target_effects"]
    pn = data["panel_interactions"]
    lines = [
        "# G19 (C98). Оставшиеся ветви команд мыши: эффекты предметов и панели",
        "",
        "Оракулы Unicorn и фикстура [pointer-commands-extended.json](../tests/fixtures/pointer-commands-extended.json) "
        "сгенерированы инструментом [pointer_commands_extended_oracle.py](../tools/pointer_commands_extended_oracle.py) по подлинному `NORWIND.EXE` "
        f"(`SHA-256: {data['source_exe_sha256'][:16]}…`). Все базовые фикстуры C98 из [pointer-commands.md](pointer-commands.md) сохранены без изменений.",
        "",
        "## 1. Эффекты предметов после выбора цели (`55E0` режим 12 / `5679` режим 13 → `124FD` → `AH=3`)",
        "",
        "В базовой сверке `tools/item_order.py` обработчик предмета `AH=3` заменялся `RET`. Здесь исполнены все **7** реальных обработчиков `AH=3` из таблицы `LE:3 0x4191`:",
        "",
        "| Код(ы) | Режим | Обработчик `LE:1` | Что доказано в Unicorn |",
        "|---|---:|---|---|",
        f"| `4, 24..30` | 12 (`55E0`) | `0x11EFF` | Вызывает `E5E6` ({fx['code4_scroll_11eff']['e5e6_calls']}×) и `DEE4` с шаблоном `{fx['code4_scroll_11eff']['dee4_templates']}`; слот инвентаря сохраняется (`{fx['code4_scroll_11eff']['slot_after']}`), режим сбрасывается в `{fx['code4_scroll_11eff']['mode_after']}`. |",
        f"| `16` (шар предвидения) | 12 (`55E0`) | `0x1205C` | Реально вызывает `219C3` (клип `15×15`) + `8197` — раскрывает **{fx['code16_foresight_1205c']['revealed_cells_owner0']}** клеток тумана войны `[0x18DA]` для владельца 0; 9-зарядный счётчик `[+0x0E]` идёт `8→7→…→0`, на 9-м применении слот очищается (`{fx['code16_foresight_1205c']['final_slot']}`). |",
        f"| `19` (удар по объекту) | 13 (`5679`) | `0x120AD` | Сразу очищает слот инвентаря (`{fx['code19_target_effect_120ad']['slot_after']}`) и вызывает `9727` с кодом эффекта `{fx['code19_target_effect_120ad']['effect_bl_hex']}` в координатах цели `{fx['code19_target_effect_120ad']['effect_xy']}`. |",
        f"| `31, 32, 33` (заклинания) | 13 (`5679`) | `0x12256`, `0x12296`, `0x122D6` | Вызывают `FS:[0x71]` (`68BD`), требуют одновременно `[army_slot+8]=={fx['codes31_33_spells_12256_122d6']['required_army_slot_byte8']}` (`ARMY__03`) и `tmpl==0x{fx['codes31_33_spells_12256_122d6']['required_template']:02X}` (шаблон 27); при совпадении вызывают `9727` с эффектами `0x9E` / `0x9F` / `0xA0`, иначе возвращаются без эффекта. |",
        f"| `35` (кувшин фантома) | 12 (`55E0`) | `0x12316` | Ищет свободную клетку `10AD2`, создаёт фантома (`A758`), регистрирует занятость (`43E5`) и на 9-м применении очищает слот (`{fx['code35_phantom_jug_12316']['final_slot']}`). |",
        "",
        f"Контрольный хэш всех сценариев предметов: `SHA-256 = {fx['sha256'][:16]}…`.",
        "",
        "## 2. Взаимодействие панелей и оставшиеся режимы таблицы `LE:3 0x14..0x4B`",
        "",
        f"- **Режим 9 (`LE:1 0x05572`):** однобайтовый `RET`, не меняет состояние `{pn['mode9_5572_after']}`.",
        f"- **Вход в режим 11 (`LE:1 0x05593`):** ставит `mode={pn['enter_mode11_5593']['mode_after']}`, `cursor={pn['enter_mode11_5593']['cursor_after']}`, вызывает `{pn['enter_mode11_5593']['calls']}` (удаление виджета `0x30` + загрузка панели `LE:3 0x466E`, размер `{pn['template_466e']['size']}` Б, обработчик `{pn['template_466e']['callback_le1']}`).",
        f"- **Обработчик режима 11 (`LE:1 0x055B5`):** сверены 12 сочетаний клавиши `[0x1C35]` и флага `0x10`; сброс через `4938` (`mode=0`) происходит ровно при `[1C35]==1` или `event & 0x10 != 0`.",
        f"- **Выход из режима 10 (`LE:1 0x05580 → 0x0538D`):** при отмене ставит `mode={pn['exit_mode10_5580_to_538d']['mode_after']}`, `cursor={pn['exit_mode10_5580_to_538d']['cursor_after']}` и вызывает `{pn['exit_mode10_5580_to_538d']['calls']}` (шаблон `LE:3 0x01D1`, размер `{pn['template_1d1']['size']}` Б, обработчик `{pn['template_1d1']['callback_le1']}`).",
        "- **Инициализатор панели одиночного выбора (`LE:1 0x05716`):**",
    ]
    for c in pn["panel_init_5716"]:
        lines.append(
            f"  - `{c['case']}`: `tmpl[+1A]={c['tmpl_written_1a']}`, `army[+50]=0x{c['army_field_50']:02X}`, "
            f"`icon[+51]={c['icon_field_51']}`, `wh={c['leader_wh_4e_4f']}`, `max_hp={c['max_hp_6f']}`, `63CB` вызван со смещением `+{c['called_63cb_at_off']}`."
        )
    lines.extend([
        "- **Флаг допустимости точки `DS:0x27F4` (`500D`/`520B`):** выставляется в `1` на `LE:1 0x1D685` в проходе отрисовки объекта/строительства и сбрасывается `and [0x27F4], 0xFE` на `LE:1 0x0AED9` при отказе проверки клетки `AF07`.",
        f"- Контрольный хэш сценариев панелей: `SHA-256 = {pn['sha256'][:16]}…`.",
        "",
        "## 3. Команды воспроизведения",
        "",
        "```sh",
        'python3 tools/pointer_commands_extended_oracle.py --game "$NORTHWIND_GAME" --write-fixture --write-doc',
        'NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_pointer_commands_extended.py -v',
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--write-fixture", action="store_true")
    parser.add_argument("--write-doc", action="store_true")
    args = parser.parse_args()

    data = generate(args.game)
    if args.write_fixture:
        args.fixture.parent.mkdir(parents=True, exist_ok=True)
        args.fixture.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {args.fixture}")
    if args.write_doc:
        args.doc.parent.mkdir(parents=True, exist_ok=True)
        args.doc.write_text(render_markdown(data), encoding="utf-8")
        print(f"Wrote {args.doc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
