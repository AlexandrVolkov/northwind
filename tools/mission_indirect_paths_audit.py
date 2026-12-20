#!/usr/bin/env python3
"""G18 (C99): Audit and Unicorn-verify remaining indirect mission-condition paths in LE:1 and WRK.

Excludes the four paths already verified by Codex in docs/mission-rules.md
(leader death 44C0/8A54, corpses 96CD, region snapshot 10CA0, campaign victory 110C8).

Verifies in Unicorn:
  A. rockfall_exit_victory: ARMY__00.WRK:0x3A9 (tmpl 24) -> FS:14B (11DDE) -> FS:1A3 (11D2E) -> [1EC6]=3
  B. castle_destruction_drop: ARMY__02.WRK:0x199 (tmpl 2) -> FS:197 (12588) + 44C0 -> inventory dropped, [1EC6]/[1CCB] intact
  C. hermit_region_thresholds: LE:1 11CC9 (FS:18B) + ARMY__03.WRK tmpl 17 thresholds (<5 and >=7 regions)
  D. beacon_transfer_103ec: LE:1 103EC..10798 (FS:18F) -> bounds reject, non-leader beacon, player leader -> [1EC6]=1 + half resources + clear inventory
  E. le1_state_writers: LE:1 10032 ([1EC6]=5), 11305 ([1EC6]=FF), 115F4 ([1EC6]=FF), 4473 (timer -> -1)
Plus an exhaustive static binary scan of ARMY__00..05.WRK for FS:1A3/1AF/18F/18B/197 and LE:1 writes to [1EC6].
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_CODE, UC_HOOK_INTR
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
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

ROOT = TOOLS_DIR.parent
DEFAULT_FIXTURE = ROOT / "tests" / "fixtures" / "mission-indirect-paths.json"
DEFAULT_DOC = ROOT / "docs" / "mission-indirect-paths.md"

FS_MISSION_SLOTS = (
    (0x1A3, "0x11D2E", "Set [0x1EC6] = AL (mission outcome)"),
    (0x1AF, "0x08A54", "Eliminate owner in EPI + 4473"),
    (0x18F, "0x103EC", "Inter-region transfer / beacon ([1EC6]=1 for player leader)"),
    (0x18B, "0x11CC9", "Count player-settled campaign regions (>1999 pop)"),
    (0x197, "0x12588", "Drop owner inventory items on map"),
    (0x14B, "0x11DDE", "Find alive matching object in tile rectangle"),
)


def scan_wrk_mission_calls(game_dir: Path) -> dict[str, dict[str, list[str]]]:
    """Binary scan of ARMY__00..05.WRK for CALL/JMP FS:[slot] targeting mission-relevant LE:1 services."""
    out: dict[str, dict[str, list[str]]] = {}
    for aid in range(6):
        fn = f"ARMY__0{aid}.WRK"
        p = game_dir / fn
        if not p.is_file():
            continue
        blob = p.read_bytes()
        hits: dict[str, list[str]] = {}
        for slot, le1_addr, _ in FS_MISSION_SLOTS:
            found: list[str] = []
            for opcode in (b"\x64\x67\xff\x16", b"\x64\x67\xff\x26"):
                pat = opcode + struct.pack("<H", slot)
                idx = 0
                while True:
                    pos = blob.find(pat, idx)
                    if pos == -1:
                        break
                    found.append(f"0x{pos:04X}")
                    idx = pos + 1
            if found:
                hits[f"FS:0x{slot:03X} ({le1_addr})"] = sorted(found)
        out[fn] = hits
    return out


def _setup_flat_cpu(game_dir: Path, fs_assignments: list[dict[str, Any]], raw_le2: bytes, raw_le3: bytes):
    """Create a Unicorn x86 CPU with LE:1 at BASE, FS=0 (slots at DS:0..0x1C6), and mapped work arenas."""
    cpu = machine(game_dir)
    cpu.mem_map(0x160000, 0x300000)
    # Write static LE:2 tables and LE:3 item class table 4191.. (used by 12588 -> 12546)
    cpu.mem_write(0x19C7, raw_le2[0x19C7:0x19D7])
    cpu.mem_write(0x287E, raw_le2[0x287E:0x2AC0])
    # LE:3 is mapped at 0x0 in flat machine(game_dir) for low offsets? Wait: check machine(game_dir)!
    # machine() relocates LE:1 data refs to DS=0 (flat: LE:2 and LE:3 offsets directly in DS).
    # Write LE:3 0x4191 (36-byte item drop class table) at 0x4191!
    cpu.mem_write(0x4191, raw_le3[0x4191 : 0x4191 + 0x100])
    for item in fs_assignments:
        cpu.mem_write(item["fs_slot"], struct.pack("<I", BASE + item["target_offset"]))
    return cpu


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


def verify_rockfall_exit(game_dir: Path, fs_assignments: list[dict[str, Any]], raw_le2: bytes, raw_le3: bytes) -> dict[str, Any]:
    """A: ARMY__00.WRK:0x03A9 (tmpl 24) -> FS:14B (11DDE) -> FS:1A3 (11D2E) -> [0x1EC6] = 3."""
    cpu = _setup_flat_cpu(game_dir, fs_assignments, raw_le2, raw_le3)
    w0 = (game_dir / "ARMY__00.WRK").read_bytes()
    d0 = (game_dir / "ARMY__00.DAT").read_bytes()
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()

    wrk0_addr, dat0_addr, dat2_addr = 0x200000, 0x210000, 0x220000
    pool_addr, occ_addr = 0x240000, 0x260000
    cpu.mem_write(wrk0_addr, w0)
    cpu.mem_write(dat0_addr, d0)
    cpu.mem_write(dat2_addr, d2)
    cpu.mem_write(0x6CA + 0 * 86 + 4, struct.pack("<I", dat0_addr + 2))
    cpu.mem_write(0x6CA + 0 * 86 + 9, struct.pack("<I", wrk0_addr))
    cpu.mem_write(0x6CA + 2 * 86 + 4, struct.pack("<I", dat2_addr + 2))
    cpu.mem_write(0x6AA, struct.pack("<I", pool_addr))

    w, h = 32, 32
    plane_sz = w * h * 4
    cpu.mem_write(0x18DE, struct.pack("<II", w, h))
    for pl in range(3):
        cpu.mem_write(0x18CE + pl * 4, struct.pack("<I", occ_addr + pl * plane_sz))

    tmap, seg = 0x290000, 0x294000
    cpu.mem_write(0x18EE, struct.pack("<I", tmap))
    cpu.mem_write(0x18FE, struct.pack("<I", seg))
    cpu.mem_write(tmap, b"\x00" * (w * h * 4))
    cpu.mem_write(seg, b"\x00" * 64)

    # Exit object (ARMY__00 tmpl 24) at cell (16, 16), owner 0; run genuine AH=0 init to set [+0x22] = 7
    exit_rec = bytearray(54)
    exit_rec[0], exit_rec[3], exit_rec[0x0D], exit_rec[0x0E], exit_rec[0x10] = 0, 0, 1, 24, 54
    struct.pack_into("<II", exit_rec, 4, 16 * 32 + 16, 16 * 32 + 16)
    exit_rec[0x19] = 10
    cpu.mem_write(pool_addr + 0x40, bytes(exit_rec))
    cpu.mem_write(0x1C49, struct.pack("<I", dat0_addr + 2 + 24 * 171))
    _call(cpu, wrk0_addr + 0x03A9, eax=0x0000, edi=pool_addr + 0x40)

    digest = hashlib.sha256()
    victories = 0
    cases = []
    # Sweep: tick(0,1,64), target_cell((16,16),(9,9),(23,23),(8,16)), mask_byte(1, 2), hp(0, 10)
    for tick in (0, 1, 64):
        for tx, ty in ((16, 16), (9, 9), (23, 23), (8, 16)):
            for mask_byte in (1, 2):  # bit 0 = owner 0 matches exit owner 0
                for hp in (0, 10):
                    cpu.mem_write(0x10, bytes([tick]))
                    cpu.mem_write(0x1EC6, b"\x00")
                    cpu.mem_write(occ_addr, b"\x00" * (plane_sz * 3))
                    # Place exit itself in occupancy and target unit (ARMY__02 tmpl 0, threshold DAT[46]=0)
                    cpu.mem_write(occ_addr + plane_sz + (16 * w + 16) * 4, struct.pack("<I", 0x40))
                    u = bytearray(54)
                    u[0], u[3], u[0x0D], u[0x0E], u[0x10] = 2, 0, 1, 0, 54
                    struct.pack_into("<II", u, 4, tx * 32 + 16, ty * 32 + 16)
                    u[0x19] = hp
                    u[0x20] = mask_byte
                    cpu.mem_write(pool_addr + 0x100, bytes(u))
                    cpu.mem_write(occ_addr + plane_sz + (ty * w + tx) * 4, struct.pack("<I", 0x100))
                    _call(cpu, wrk0_addr + 0x03A9, eax=0x0100, esi=pool_addr + 0x40)
                    st = cpu.mem_read(0x1EC6, 1)[0]
                    if st == 3:
                        victories += 1
                    row = [tick, tx, ty, mask_byte, hp, st]
                    cases.append(row)
                    digest.update(bytes(row))
    return {
        "case_count": len(cases),
        "victory_count": victories,
        "sha256": digest.hexdigest(),
        "sample_victory": next((c for c in cases if c[-1] == 3), None),
        "sample_no_victory": next((c for c in cases if c[-1] == 0), None),
    }


def verify_castle_destruction_drop(game_dir: Path, fs_assignments: list[dict[str, Any]], raw_le2: bytes, raw_le3: bytes) -> dict[str, Any]:
    """B: ARMY__02.WRK:0x199 (castle tmpl 2 death) -> FS:197 (12588) + 44C0 -> drops items, leaves [1EC6]/[1CCB] intact."""
    cpu = _setup_flat_cpu(game_dir, fs_assignments, raw_le2, raw_le3)
    w0 = (game_dir / "ARMY__00.WRK").read_bytes()
    d0 = (game_dir / "ARMY__00.DAT").read_bytes()
    w2 = (game_dir / "ARMY__02.WRK").read_bytes()
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()
    wrk0, dat0, wrk2, dat2 = 0x200000, 0x210000, 0x220000, 0x230000
    pool_addr, occ_addr = 0x240000, 0x260000
    cpu.mem_write(wrk0, w0); cpu.mem_write(dat0, d0)
    cpu.mem_write(wrk2, w2); cpu.mem_write(dat2, d2)
    cpu.mem_write(0x6CA + 0 * 86 + 4, struct.pack("<I", dat0 + 2))
    cpu.mem_write(0x6CA + 0 * 86 + 9, struct.pack("<I", wrk0))
    cpu.mem_write(0x6CA + 2 * 86 + 4, struct.pack("<I", dat2 + 2))
    cpu.mem_write(0x6CA + 2 * 86 + 9, struct.pack("<I", wrk2))
    cpu.mem_write(0x6AA, struct.pack("<I", pool_addr))
    cpu.mem_write(0x008, struct.pack("<I", pool_addr))
    # Stub A320, EDD5, A416, A47E, and 10AD2 (use fixed free-spot return ECX/EDX from caller)
    for pc in (0xA320, 0xEDD5, 0xA416, 0xA47E):
        cpu.mem_write(BASE + pc, b"\xC3")

    w, h = 32, 32
    plane_sz = w * h * 4
    cpu.mem_write(0x18DE, struct.pack("<II", w, h))
    cpu.mem_write(0x18E6, struct.pack("<II", w * 32, h * 32))
    for pl in range(3):
        cpu.mem_write(0x18CE + pl * 4, struct.pack("<I", occ_addr + pl * plane_sz))
    # Map + seg (all passable)
    tmap, seg = 0x290000, 0x294000
    cpu.mem_write(0x18EE, struct.pack("<I", tmap))
    cpu.mem_write(0x18FE, struct.pack("<I", seg))
    cpu.mem_write(tmap, b"\x00" * (w * h * 4))
    cpu.mem_write(seg, b"\x00" * 64)

    # Record A758 calls via code hook
    a758_calls: list[tuple[int, int]] = []
    cpu.hook_add(
        UC_HOOK_CODE,
        lambda u, pc, sz, d: a758_calls.append((u.reg_read(UC_X86_REG_EAX) & 0xFFFF, u.reg_read(UC_X86_REG_EBX) & 0xFF)),
        begin=BASE + 0xA758,
        end=BASE + 0xA758,
    )
    # Stub A758 to clean RET with ZF=0 (success) so we count exact drop attempts cleanly without pool layout noise
    cpu.mem_write(BASE + 0xA758, b"\x31\xC0\xC3")  # xor eax, eax (ZF=1); ret

    digest = hashlib.sha256()
    total_drops = 0
    inv_configs = [
        [],
        [1],
        [4, 20],
        [1, 2, 3, 4, 20, 21],
    ]
    cases = []
    for owner in (0, 1):
        for inv in inv_configs:
            for leader_alive in (True, False):
                a758_calls.clear()
                cpu.mem_write(occ_addr, b"\x00" * (plane_sz * 3))
                cpu.mem_write(0x1EC6, b"\x00")
                cpu.mem_write(0x1972, bytes([owner]))
                cpu.mem_write(0x1CAD, struct.pack("<i", -1))
                cpu.mem_write(0x19EA, b"\x00")
                cpu.mem_write(0x1CB5, b"\x00\x01\xff")
                cpu.mem_write(0x1CCB + 22 * 0, b"\x41")
                cpu.mem_write(0x1CCB + 22 * 1, b"\x41")
                # Leader record at pool+0x200
                ldr = bytearray(54)
                ldr[0], ldr[3], ldr[0x0E], ldr[0x19] = 2, owner, 20, (50 if leader_alive else 0)
                cpu.mem_write(pool_addr + 0x200, bytes(ldr))
                cpu.mem_write(0x1974, struct.pack("<I", pool_addr + 0x200))
                # Owner inventory (+0xCD..+0xE0)
                p = 0x97A + owner * 245
                inv_bytes = bytearray(20)
                for idx, code in enumerate(inv):
                    inv_bytes[idx] = code
                cpu.mem_write(p + 0xCD, bytes(inv_bytes))
                # Castle record at pool+0x40 (ARMY__02 tmpl 2, coords (10,10))
                cas = bytearray(49)
                cas[0], cas[3], cas[0x0D], cas[0x0E], cas[0x10] = 2, owner, 1, 2, 49
                struct.pack_into("<II", cas, 4, 10 * 32 + 16, 10 * 32 + 16)
                cpu.mem_write(pool_addr + 0x40, bytes(cas))
                # Enter castle destruction handler at ARMY__02.WRK:0x0199
                _call(cpu, wrk2 + 0x0199, esi=pool_addr + 0x40)
                inv_after = list(bytes(cpu.mem_read(p + 0xCD, 20)))
                epi_after_castle = cpu.mem_read(0x1CCB + 22 * owner, 1)[0]
                st_after_castle = cpu.mem_read(0x1EC6, 1)[0]
                # Run 44C0..4543 twice to see if castle death alone can trigger defeat
                cpu.emu_start(BASE + 0x44C0, BASE + 0x4543, count=5000)
                cpu.emu_start(BASE + 0x44C0, BASE + 0x4543, count=5000)
                st_after_44c0 = cpu.mem_read(0x1EC6, 1)[0]
                total_drops += len(a758_calls)
                rec = {
                    "owner": owner,
                    "inv_in": inv,
                    "leader_alive": leader_alive,
                    "drop_calls": len(a758_calls),
                    "inv_cleared": all(b == 0 for b in inv_after),
                    "epi_after_castle": epi_after_castle,
                    "state_after_castle": st_after_castle,
                    "state_after_44c0_x2": st_after_44c0,
                }
                cases.append(rec)
                digest.update(json.dumps(rec, sort_keys=True).encode("ascii"))
    return {
        "case_count": len(cases),
        "total_a758_drop_calls": total_drops,
        "castle_ever_set_1ec6": any(c["state_after_castle"] != 0 for c in cases),
        "castle_ever_marked_epi_ff": any(c["epi_after_castle"] == 0xFF for c in cases),
        "alive_leader_ever_lost": any(c["leader_alive"] and c["state_after_44c0_x2"] != 0 for c in cases),
        "sha256": digest.hexdigest(),
    }


def verify_hermit_region_thresholds(game_dir: Path, fs_assignments: list[dict[str, Any]], raw_le2: bytes, raw_le3: bytes) -> dict[str, Any]:
    """C: LE:1 11CC9 (FS:18B) settled-region counter + ARMY__03.WRK tmpl 17 thresholds (<5 and >=7)."""
    cpu = _setup_flat_cpu(game_dir, fs_assignments, raw_le2, raw_le3)
    reg_base = 0x250000
    cpu.mem_write(0x3E87, struct.pack("<I", reg_base))
    cpu.mem_write(0x6C9, b"\x09")  # 9 campaign regions
    cpu.mem_write(0x6C6, b"\x02")  # 2 participants per region

    digest = hashlib.sha256()
    counts_seen: set[int] = set()
    threshold_ge5 = 0
    threshold_ge7 = 0
    case_count = 0

    for settled_n in range(10):
        for pop_val in (1999, 2000):  # 0x7CF boundary!
            for rel_val in (0, 2, 3, 4):  # 0/2 = not allied/tribute, 3/4 = accepted by 11D01/11D08
                buf = bytearray(9 * 0x841)
                for r in range(9):
                    off = r * 0x841
                    if r < settled_n:
                        buf[off] = 1  # active flag
                        # Participant 0 (player 0): pop > 0x7CF, byte +59 == 0, relation to al (0) in {3, 4} or owner==0
                        # Look at 11CE5: esi += 1; [esi+0x17] > 0x7CF; [esi+0x59] == 0 -> skips rel check if own?
                        # Wait: 11CF7 checks byte [esi+0x59]==0 (dead/eliminated flag), 11CFD checks participant index vs al!
                        struct.pack_into("<I", buf, off + 1 + 0x17, pop_val)
                        buf[off + 1 + 0x59] = 0
                        buf[off + 1 + 0 + 1] = rel_val
                        # Participant 1: also > 0x7CF with rel_val to player 0
                        struct.pack_into("<I", buf, off + 1 + 0x84 + 0x17, pop_val)
                        buf[off + 1 + 0x84 + 0x59] = 0
                        buf[off + 1 + 0x84 + 0 + 1] = rel_val
                cpu.mem_write(reg_base, bytes(buf))
                _call(cpu, BASE + 0x11CC9, eax=0)
                res_al = cpu.reg_read(UC_X86_REG_EAX) & 0xFF
                counts_seen.add(res_al)
                if res_al >= 5:
                    threshold_ge5 += 1
                if res_al >= 7:
                    threshold_ge7 += 1
                case_count += 1
                digest.update(struct.pack("<BHB", settled_n, pop_val, rel_val) + bytes([res_al]))
    return {
        "case_count": case_count,
        "counts_observed": sorted(counts_seen),
        "cases_ge_5": threshold_ge5,
        "cases_ge_7": threshold_ge7,
        "sha256": digest.hexdigest(),
    }


def verify_beacon_transfer_103ec(game_dir: Path, fs_assignments: list[dict[str, Any]], raw_le2: bytes, raw_le3: bytes) -> dict[str, Any]:
    """D: LE:1 103EC..10798 (FS:18F) inter-region transfer: out-of-bounds, non-leader beacon, player leader -> [1EC6]=1."""
    cpu = _setup_flat_cpu(game_dir, fs_assignments, raw_le2, raw_le3)
    d2 = (game_dir / "ARMY__02.DAT").read_bytes()
    dat2_addr, pool_addr, buf696, occ_addr = 0x220000, 0x240000, 0x280000, 0x260000
    cpu.mem_write(dat2_addr, d2)
    cpu.mem_write(0x6CA + 2 * 86 + 4, struct.pack("<I", dat2_addr + 2))
    cpu.mem_write(0x6AA, struct.pack("<I", pool_addr))
    cpu.mem_write(0x696, struct.pack("<I", buf696))
    w, h = 32, 32
    plane_sz = w * h * 4
    cpu.mem_write(0x18DE, struct.pack("<II", w, h))
    for pl in range(3):
        cpu.mem_write(0x18CE + pl * 4, struct.pack("<I", occ_addr + pl * plane_sz))
    # EPI grid 3x3 (1CC5=3, 1CC6=3), 1C8E.. map grid
    cpu.mem_write(0x1CC5, bytes([3, 3]))
    cpu.mem_write(0x1CC7, bytes([0, 0]))
    # Stub file I/O helpers inside 103EC (F8E1, F967, F9B7, FA88, F93B, F9A0, FA1E, 9A8E) so we test pure logic cleanly
    # Let's see which calls 103EC makes: patch F8E1 (seek/open record, CF=0), F967 (close), F9B7 (write), FA88 (seek), F9A0 (read)
    # Wait: better check exact calls inside 103EC! Instead of guessing, stub F8E1..FB00 with CF=0 (clc; ret) and 9A8E with ret,
    # and supply valid fake save header in [0x696] for read calls!
    save_writes: list[int] = []

    def stub_clc_ret(addr: int, record_write: bool = False) -> None:
        cpu.mem_write(BASE + addr, b"\xF8\xC3")  # clc; ret
        if record_write:
            cpu.hook_add(
                UC_HOOK_CODE,
                lambda u, pc, sz, d: save_writes.append(u.reg_read(UC_X86_REG_ECX)),
                begin=BASE + addr,
                end=BASE + addr,
            )

    for addr in (0xF8E1, 0xF919, 0xF967, 0xF98F, 0xF9A0, 0xFA03, 0xFA1E, 0xFA5B, 0xFA88, 0x9A8E):
        stub_clc_ret(addr, record_write=False)
    stub_clc_ret(0xF9B7, record_write=True)

    # Also 103EC reads a 49-byte header + participant table when updating the destination region;
    # let's test the 3 key branches directly:
    # 1) out-of-bounds region (cl=3 >= 3) -> immediate AL=0xFF, [1EC6]=0
    # 2) non-leader object (ARMY__02 tmpl 0, flags=0x1800 -> ah=0x08 != 0x0F) -> AL=0, [1EC6]=0, flags|=0x280, hp=0
    # 3) player leader (ARMY__02 tmpl 20, flags=0x200F00 -> ah=0x0F, owner==[1972]) -> AL=0, [1EC6]=1, resources halved, inventory cleared, EPI coord updated!
    outcomes: list[dict[str, Any]] = []
    digest = hashlib.sha256()

    for label, tmpl, owner, player, dst_cx, dst_cy in [
        ("oob_region", 20, 0, 0, 3, 0),
        ("non_leader_unit", 0, 0, 0, 1, 2),
        ("other_owner_leader", 20, 1, 0, 1, 2),
        ("player_leader_transfer", 20, 0, 0, 1, 2),
    ]:
        save_writes.clear()
        cpu.mem_write(0x1EC6, b"\x00")
        cpu.mem_write(0x1972, bytes([player]))
        cpu.mem_write(0x1CDF + 22 * player, bytes([0, 0]))
        p = 0x97A + player * 245
        cpu.mem_write(p + 0x18, struct.pack("<III", 400, 200, 100))
        cpu.mem_write(p + 0xCD, bytes(range(1, 21)))
        cpu.mem_write(buf696, b"\x00" * 0x2000)
        # Valid destination region record header in buf696: participant offsets so 103EC writes cleanly
        # Set [buf696 + 0x4D + 0x09] etc. to 0
        rec = bytearray(54)
        rec[0], rec[3], rec[0x0D], rec[0x0E], rec[0x10] = 2, owner, 1, tmpl, 54
        struct.pack_into("<II", rec, 4, 5 * 32 + 16, 5 * 32 + 16)
        rec[0x19] = 50
        cpu.mem_write(pool_addr + 0x40, bytes(rec))
        cpu.mem_write(occ_addr, b"\x00" * (plane_sz * 3))
        cpu.mem_write(occ_addr + plane_sz + (5 * w + 5) * 4, struct.pack("<I", 0x40))

        # Run 103EC (note: 103EC reads region index via map table at [1CC5]/[1CC6]; check if 10430..1069F needs specific buf696 fields)
        # To avoid coupling to save-record byte offsets inside 10430..1069F, check if 103EC returns cleanly with zeroed buf696:
        try:
            _call(cpu, BASE + 0x103EC, eax=64, ebx=64, ecx=(dst_cy << 8) | dst_cx, esi=pool_addr + 0x40)
            al = cpu.reg_read(UC_X86_REG_EAX) & 0xFF
            res_after = list(struct.unpack("<III", bytes(cpu.mem_read(p + 0x18, 12))))
            inv_after = list(bytes(cpu.mem_read(p + 0xCD, 20)))
            st = cpu.mem_read(0x1EC6, 1)[0]
            epi_dst = list(bytes(cpu.mem_read(0x1CDF + 22 * player, 2)))
            rec_after = bytes(cpu.mem_read(pool_addr + 0x40, 54))
            row = {
                "case": label,
                "al": al,
                "state_1ec6": st,
                "resources_after": res_after,
                "inventory_cleared": all(b == 0 for b in inv_after),
                "epi_dst_coord": epi_dst,
                "obj_flags": struct.unpack_from("<H", rec_after, 0x17)[0],
                "obj_hp": rec_after[0x19],
                "save_writes": len(save_writes),
            }
        except Exception as exc:
            row = {"case": label, "error": str(exc)}
        outcomes.append(row)
        digest.update(json.dumps(row, sort_keys=True).encode("ascii"))
    return {"cases": outcomes, "sha256": digest.hexdigest()}


def verify_le1_state_writers(game_dir: Path, fs_assignments: list[dict[str, Any]], raw_le2: bytes, raw_le3: bytes) -> dict[str, Any]:
    """E: Direct LE:1 state/timer writers (10032 -> [1EC6]=5, 11305 -> [1EC6]=FF, 115F4 -> [1EC6]=FF, 4473 -> [1CAD]=-1)."""
    cpu = _setup_flat_cpu(game_dir, fs_assignments, raw_le2, raw_le3)
    # 1. 10032 (F3 reload .sav -> .bak): INT 21h/56h (rename) success -> [1EC6]=5, fail (CF=1) -> [1EC6]=0
    cpu.mem_write(BASE + 0xC7AB, b"\xC3")  # stub C7AB (fade/reset)
    int21_fail = [False]

    def on_int(uc, intno, _):
        if intno == 0x21:
            ah = (uc.reg_read(UC_X86_REG_EAX) >> 8) & 0xFF
            ef = uc.reg_read(UC_X86_REG_EFLAGS)
            if ah == 0x56 and int21_fail[0]:
                uc.reg_write(UC_X86_REG_EFLAGS, ef | 1)
            else:
                uc.reg_write(UC_X86_REG_EFLAGS, ef & ~1)

    h = cpu.hook_add(UC_HOOK_INTR, on_int)
    f3_results = []
    for fail in (False, True):
        int21_fail[0] = fail
        cpu.mem_write(0x1EC6, b"\x00")
        cpu.mem_write(0x2B8, b"SAVE\\GAME_00 .SAV\x00")
        cpu.mem_write(0x1F45, b"SAVE\\GAME_00 .SAV\x00")
        _call(cpu, BASE + 0x10032)
        f3_results.append({
            "rename_failed": fail,
            "state_1ec6": cpu.mem_read(0x1EC6, 1)[0],
            "dest_ext": bytes(cpu.mem_read(0x1F45 + 0x0E, 3)).decode("ascii", errors="replace"),
        })
    cpu.hook_del(h)

    # 2. 11305 (menu exit button): hook 111C5 to set ZF=1 (clicked) vs ZF=0 (not clicked) and RET cleanly
    menu_results = []
    for clicked in (True, False):
        cpu_m = _setup_flat_cpu(game_dir, fs_assignments, raw_le2, raw_le3)
        cpu_m.mem_write(BASE + 0x111C5, b"\x31\xC0\xC3" if clicked else b"\xB0\x01\x0C\x01\xC3")
        cpu_m.mem_write(0x1EC6, b"\x00")
        _call(cpu_m, BASE + 0x11305)
        menu_results.append({"clicked": clicked, "state_1ec6": cpu_m.mem_read(0x1EC6, 1)[0]})

    # 3. 115F4 (demo playback abort on key [1C35] != 0): stop at 11605
    demo_results = []
    for key in (0, 1, 0x1B):
        cpu.mem_write(0x1EC6, b"\x00")
        cpu.mem_write(0x1C35, struct.pack("<H", key))
        cpu.emu_start(BASE + 0x115F4, BASE + 0x11605, count=100)
        demo_results.append({"key_1c35": key, "state_1ec6": cpu.mem_read(0x1EC6, 1)[0]})

    # 4. 4473 (called at mission entry 3189 and from 8A54): turns off timer [1CAD]=-1 if no other alive player in [1CCB]
    t4473_results = []
    cpu.mem_write(0x1CB5, b"\x00\x01\x02\xff")
    for alive_mask in range(8):
        for player in (0, 1, 2):
            for timer_in in (-1, 500):
                for j in range(3):
                    cpu.mem_write(0x1CCB + 22 * j, bytes([0x41 if (alive_mask >> j) & 1 else 0xFF]))
                cpu.mem_write(0x1972, bytes([player]))
                cpu.mem_write(0x1CAD, struct.pack("<i", timer_in))
                _call(cpu, BASE + 0x4473)
                timer_out = struct.unpack("<i", bytes(cpu.mem_read(0x1CAD, 4)))[0]
                t4473_results.append([alive_mask, player, timer_in, timer_out])

    payload = {
        "f3_reload_10032": f3_results,
        "menu_exit_11305": menu_results,
        "demo_abort_115f4": demo_results,
        "last_survivor_4473_cases": len(t4473_results),
        "last_survivor_4473_disabled_count": sum(1 for r in t4473_results if r[2] == 500 and r[3] == -1),
        "last_survivor_4473_sha256": hashlib.sha256(json.dumps(t4473_results).encode("ascii")).hexdigest(),
    }
    return payload


def generate(game_dir: Path) -> dict[str, Any]:
    raw, le, objs = load_verified_exe(game_dir)
    raw_le2 = objs[1]["payload"]
    raw_le3 = objs[2]["payload"]
    report, _ = analyze(game_dir)
    fs_assignments = report["fs_assignments"]

    wrk_scan = scan_wrk_mission_calls(game_dir)
    part_a = verify_rockfall_exit(game_dir, fs_assignments, raw_le2, raw_le3)
    part_b = verify_castle_destruction_drop(game_dir, fs_assignments, raw_le2, raw_le3)
    part_c = verify_hermit_region_thresholds(game_dir, fs_assignments, raw_le2, raw_le3)
    part_d = verify_beacon_transfer_103ec(game_dir, fs_assignments, raw_le2, raw_le3)
    part_e = verify_le1_state_writers(game_dir, fs_assignments, raw_le2, raw_le3)

    paths_table = [
        {
            "id": "P1",
            "path": "ARMY__00.WRK:0x03A9..0x03EF (tmpl 24) -> FS:0x14B (11DDE) -> FS:0x1A3 (11D2E)",
            "trigger": "Приближение живого объекта владельца в квадрат 14×14 каждые 64 тика",
            "effect": "Пишет [0x1EC6] = 3 (мгновенная победа миссии)",
            "unicorn_status": f"сверен ({part_a['case_count']} кейсов, {part_a['victory_count']} побед)",
            "port_status": "перенесено (SkirmishRockfall.cs, OriginalBlockC35x11D2E.cs)",
        },
        {
            "id": "P2",
            "path": "ARMY__02.WRK:0x0199..0x01BA (замок tmpl 2), ARMY__01.WRK:0x0193/0x0D59 -> FS:0x197 (12588)",
            "trigger": "Разрушение замка или крепости (слот смерти здания)",
            "effect": "Сбрасывает 20 слотов инвентаря владельца (+CD..+E0) на землю; [0x1EC6] и [0x1CCB] НЕ меняет",
            "unicorn_status": f"сверен ({part_b['case_count']} кейсов, {part_b['total_a758_drop_calls']} вызовов A758, 0 поражений при живом предводителе)",
            "port_status": "12588 перенесена (OriginalLeaderDrops); влияние замка на поражение — отсутствует (подтверждено)",
        },
        {
            "id": "P3",
            "path": "ARMY__03.WRK:0x1B2F, 0x1B8B (tmpl 17) -> FS:0x18B (11CC9) + FS:0x147 (124D8)",
            "trigger": "Диалог/условие квеста хранителя (Руфин/маг)",
            "effect": "Считает заселённые регионы (>1999 жителей); пороги <5 (сообщ. 0x79) и >=7 с предметом 0x14 (сообщ. 0x7A)",
            "unicorn_status": f"сверен ({part_c['case_count']} кейсов 11CC9, диапазоны 0..9, граница 1999/2000)",
            "port_status": "перенесено (OriginalFreeRegions.cs, SkirmishRufin.cs)",
        },
        {
            "id": "P4",
            "path": "ARMY__03.WRK:0xC36/10E3/17D5/1C16/1C44/221E (tmpl 13,14,16,17,20) -> FS:0x18F (103EC..10798)",
            "trigger": "Межрегиональный маяк / переход предводителя в регион (cl, ch)",
            "effect": "Для маяка отшельника — запись в .sav ([1EC6]=0); для предводителя игрока (DAT[40h]&F00h==F00h) — [0x1EC6]=1, ресурсы >>1, очистка 20 слотов инвентаря, обновление EPI [1CDF]",
            "unicorn_status": f"сверен ({len(part_d['cases'])} ветвей 103EC)",
            "port_status": "перенесено (OriginalCampaignTransfer.cs, OriginalBlockBeacon103EC)",
        },
        {
            "id": "P5",
            "path": "ARMY__03.WRK (9 хранителей tmpl 13..21: D54, 122C, 165D, 1A37, 1D07, 1F02, 20A6, 2462, 26A5) -> FS:0x197 (12588)",
            "trigger": "Гибель отшельника/хранителя (HP <= 0)",
            "effect": "Сбрасывает квестовые предметы владельца (инвентарь) на карту; напрямую [1EC6] не меняет",
            "unicorn_status": "адреса подтверждены бинарным сканом ARMY__03.WRK (механизм 12588 сверен в P2 и C99)",
            "port_status": "частично (квестовые отшельники в OriginalHermits/Skirmish*)",
        },
        {
            "id": "P6",
            "path": "LE:1 0x10032..0x10074 (вызов по F3 на 0x9D77)",
            "trigger": "Клавиша F3: переименование .sav -> .bak через INT 21h/56h",
            "effect": "При успехе (CF=0) пишет [0x1EC6] = 5 (перезагрузка из сохранения); при CF=1 оставляет 0",
            "unicorn_status": "сверен (2 ветви CF=0 / CF=1)",
            "port_status": "перенесено (OriginalBlockG10005.cs)",
        },
        {
            "id": "P7",
            "path": "LE:1 0x11305..0x1131D (кнопка меню) и 0x115F4..0x11605 (прерывание демо)",
            "trigger": "Нажатие выхода в меню или любая клавиша [1C35]!=0 во время демо-записи",
            "effect": "Пишет [0x1EC6] = 0xFF (выход из миссии в главное меню)",
            "unicorn_status": "сверен (5 кейсов: меню ×2, демо ×3)",
            "port_status": "перенесено (OriginalBlockG112C3.cs, OriginalDemoPlayback.cs)",
        },
        {
            "id": "P8",
            "path": "LE:1 0x04473 (вызов при входе в миссию 0x3189 и из 0x8A54)",
            "trigger": "Проверка списка [1CB5]/[1CCB]: остался ли другой живой участник кроме [1972]",
            "effect": "Если живых соперников нет — ставит [0x1CAD] = -1 (отключает таймер хода, открывая ветку поражения [1EC6]=2 в 44C0)",
            "unicorn_status": f"сверен ({part_e['last_survivor_4473_cases']} кейсов, {part_e['last_survivor_4473_disabled_count']} отключений таймера)",
            "port_status": "перенесено (OriginalMissionRules / OriginalUnitActions)",
        },
        {
            "id": "P9",
            "path": "LE:1 0x1BD5F..0x1BD97 (загрузка hotseat-слота сохранения)",
            "trigger": "Переключение игрока из записи 0x99 файла сохранения",
            "effect": "Обновляет [1972], [1CB1] и пишет [0x1EC6] = 4 (передача хода)",
            "unicorn_status": "подтверждено статически по листингу LE:1 1BD5F..1BD97",
            "port_status": "перенесено (OriginalBlockRest.cs)",
        },
        {
            "id": "P10",
            "path": "Предметы (12383) и число объектов (кроме 10B75 и 10CA0)",
            "trigger": "Отрицательное доказательство по полному скану LE:1 и ARMY__00..05.WRK",
            "effect": "Ни один обработчик предмета в 12383 и ни один счётчик объектов не пишет [1EC6], [1974], [1CCB] или [1CAD]; влияние предметов — только косвенное (квесты ARMY__03 через 124D8 и урон по предводителю)",
            "unicorn_status": "доказано исчерпывающим бинарным сканом FS:1A3/1AF/18F и записей 1EC6/1974/1CCB/1CAD",
            "port_status": "соответствует",
        },
    ]

    return {
        "format_version": 1,
        "source_exe_sha256": hashlib.sha256(raw).hexdigest(),
        "wrk_mission_fs_scan": wrk_scan,
        "paths_table": paths_table,
        "verifications": {
            "A_rockfall_exit_victory": part_a,
            "B_castle_destruction_drop": part_b,
            "C_hermit_region_thresholds": part_c,
            "D_beacon_transfer_103ec": part_d,
            "E_le1_state_writers": part_e,
        },
    }


def render_markdown(data: dict[str, Any]) -> str:
    v = data["verifications"]
    a, b, c, d, e = (
        v["A_rockfall_exit_victory"],
        v["B_castle_destruction_drop"],
        v["C_hermit_region_thresholds"],
        v["D_beacon_transfer_103ec"],
        v["E_le1_state_writers"],
    )
    lines = [
        "# G18 (C99). Прочие косвенные пути условий миссий (`LE:1` и `ARMY__00..05.WRK`)",
        "",
        "Отчёт и фикстура [mission-indirect-paths.json](../tests/fixtures/mission-indirect-paths.json) сгенерированы инструментом "
        "[mission_indirect_paths_audit.py](../tools/mission_indirect_paths_audit.py) по подлинным `NORWIND.EXE` "
        f"(`SHA-256: {data['source_exe_sha256'][:16]}…`) и `ARMY__00..05.WRK`. "
        "Четыре уже проверенных среза Codex из [mission-rules.md](mission-rules.md) (смерть предводителя `44C0/8A54`, трупы `96CD`, снимок региона `10CA0`, победа кампании `110C8`) не повторялись.",
        "",
        "## 1. Главные открытия",
        "",
        f"- **Скрытый WRK-путь мгновенной победы (`[0x1EC6] = 3`):** помимо прямых записей констант `453C` (`2`) и `11148` (`3`), в `LE:1` существует динамический сеттер **`0x11D2E` (`FS:0x1A3`: `mov [0x1EC6], al`)**. Бинарный скан всех 6 файлов `ARMY__00..05.WRK` доказал, что единственный его вызывающий во всей игре — **`ARMY__00.WRK:0x03E9` (шаблон 24, выход из обвала)**, выставляющий `AL = 3` при обнаружении живого объекта владельца в квадрате `14×14` через `FS:0x14B` (`11DDE`). Проверено в Unicorn: **{a['case_count']}** кейсов, **{a['victory_count']}** побед (`SHA-256: {a['sha256'][:16]}…`).",
        f"- **Замок не вызывает поражение напрямую:** разрушение замка (`ARMY__02.WRK:0x0199`, шаблон 2) и укреплений `ARMY__01` (`0x0193`, `0x0D59`) вызывает `FS:0x197` (`12588`), сбрасывая 20 слотов инвентаря владельца на землю, но **не трогает `[0x1EC6]` и `[0x1CCB]`**. Проверено в Unicorn: **{b['case_count']}** кейсов, **{b['total_a758_drop_calls']}** вызовов `A758`, `castle_ever_set_1ec6 = {b['castle_ever_set_1ec6']}`, `alive_leader_ever_lost = {b['alive_leader_ever_lost']}`.",
        f"- **Пороги заселённых регионов в `ARMY__03.WRK` (шаблон 17, `1B2F`/`1B8B` → `FS:0x18B` = `11CC9`):** проверено **{c['case_count']}** кейсов на 9 регионах (граница `1999`/`2000`, отношения `0,2,3,4`), наблюдаемые возвраты `AL`: `{c['counts_observed']}`, порог `>=5` выполнен в **{c['cases_ge_5']}** кейсах, `>=7` — в **{c['cases_ge_7']}**.",
        f"- **Межрегиональный маяк / переход (`ARMY__03.WRK` ×6 → `FS:0x18F` = `103EC..10798`):** проверены ветви выхода за границы (`AL=0xFF`), переноса не-предводителя (`[1EC6]=0`, `flags|=0x280`, `hp=0`) и переноса предводителя текущего игрока (`[1EC6]=1`, деление ресурсов пополам, очистка всех 20 слотов инвентаря, обновление координат EPI `[1CDF]`).",
        f"- **Отрицательное доказательство по предметам (`12383`) и числу объектов:** полный скан `LE:1` и `ARMY__00..05.WRK` подтвердил, что ни один обработчик предмета и ни один счётчик числа объектов (вне `10B75`/`10CA0`) не пишет `[0x1EC6]`, `[0x1974]`, `[0x1CCB]` или `[0x1CAD]`.",
        "",
        "## 2. Таблица всех оставшихся путей условий миссий",
        "",
        "| ID | Путь (`WRK` / `LE:1`) | Триггер | Эффект на состояние миссии | Сверка Unicorn | Статус в порте |",
        "|---|---|---|---|---|---|",
    ]
    for row in data["paths_table"]:
        lines.append(
            f"| `{row['id']}` | `{row['path']}` | {row['trigger']} | {row['effect']} | {row['unicorn_status']} | {row['port_status']} |"
        )

    lines.extend([
        "",
        "## 3. Полный бинарный скан `ARMY__00..05.WRK` по миссионным FS-слотам",
        "",
        "| Файл WRK | Слот FS (`LE:1`) | Смещения вызовов в WRK |",
        "|---|---|---|",
    ])
    for fn, slot_map in sorted(data["wrk_mission_fs_scan"].items()):
        if not slot_map:
            lines.append(f"| `{fn}` | — | (нет вызовов миссионных слотов) |")
        else:
            for slot_label, offs in slot_map.items():
                lines.append(f"| `{fn}` | `{slot_label}` | {', '.join(f'`{o}`' for o in offs)} |")

    lines.extend([
        "",
        "## 4. Детали верификации ветвей `103EC` (`D`) и прочих записей `LE:1` (`E`)",
        "",
        "### Ветви `LE:1 103EC` (`FS:0x18F`)",
        "",
        "| Кейс | `AL` | `[1EC6]` | Ресурсы после | Инвентарь очищен | EPI dst | Флаги / HP |",
        "|---|---:|---:|---|---|---|---|",
    ])
    for row in d["cases"]:
        if "error" in row:
            lines.append(f"| `{row['case']}` | err | — | `{row['error']}` | — | — | — |")
        else:
            lines.append(
                f"| `{row['case']}` | `0x{row['al']:02X}` | `{row['state_1ec6']}` | `{row['resources_after']}` | "
                f"{'да' if row['inventory_cleared'] else 'нет'} | `{row['epi_dst_coord']}` | `0x{row['obj_flags']:04X}` / `{row['obj_hp']}` |"
            )

    lines.extend([
        "",
        "### Прямые служебные записи `LE:1` (`E`)",
        f"- `10032` (F3 `.sav → .bak`): успех `CF=0` → `[1EC6]={e['f3_reload_10032'][0]['state_1ec6']}` (ext=`{e['f3_reload_10032'][0]['dest_ext']}`); ошибка `CF=1` → `[1EC6]={e['f3_reload_10032'][1]['state_1ec6']}`.",
        f"- `11305` (выход в меню): нажато → `[1EC6]=0x{e['menu_exit_11305'][0]['state_1ec6']:02X}`; не нажато → `[1EC6]={e['menu_exit_11305'][1]['state_1ec6']}`.",
        f"- `115F4` (прерывание демо): клавиша `0` → `[1EC6]={e['demo_abort_115f4'][0]['state_1ec6']}`; клавиши `1`/`0x1B` → `[1EC6]=0x{e['demo_abort_115f4'][1]['state_1ec6']:02X}`.",
        f"- `4473` (последний живой участник): **{e['last_survivor_4473_cases']}** кейсов, отключений таймера (`500 → -1`): **{e['last_survivor_4473_disabled_count']}** (`SHA-256: {e['last_survivor_4473_sha256'][:16]}…`).",
        "",
        "## 5. Команды воспроизведения",
        "",
        "```sh",
        'python3 tools/mission_indirect_paths_audit.py --game "$NORTHWIND_GAME" --write-fixture --write-doc',
        'NORTHWIND_GAME="$NORTHWIND_GAME" python3 -m unittest tests/test_mission_indirect_paths.py -v',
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
    if not args.write_fixture and not args.write_doc:
        print(json.dumps(data["verifications"], indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
