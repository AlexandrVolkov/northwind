"""Native C120 loading host with the real initial images/relocations audited by G8/G16.

No files or instructions owned by Gemini are modified. Only DOS/DPMI are hosted.
"""

import struct
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import *
from fs_initialization_audit import load_verified_exe, extract_le1_fixups, make_descriptor, ldt_selector
from campaign_initial_memory_audit import extract_le3_fixups
from verify_campaign_marks import BASE, STOP
from scenario_campaign_read import FS, GDT
from scenario_full_load import L3


def run(cpu, entry, eax=0, ebx=0, count=100_000_000, esi=0):
    cpu.mem_write(0x80000, struct.pack("<I", STOP))
    for reg in [
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDX,
        UC_X86_REG_ESI,
        UC_X86_REG_EDI,
        UC_X86_REG_EBP,
    ]:
        cpu.reg_write(reg, 0)
    cpu.reg_write(UC_X86_REG_EAX, eax)
    cpu.reg_write(UC_X86_REG_EBX, ebx)
    cpu.reg_write(UC_X86_REG_ESI, esi)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    cpu.reg_write(UC_X86_REG_EFLAGS, 2)
    # Hooks/mutations may be installed after a loader has already translated these blocks.
    cpu.ctl_remove_cache(BASE, BASE + 0x40000)
    cpu.emu_start(BASE + entry, STOP, count=count)
    if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
        raise ValueError(("Native return", hex(entry), hex(cpu.reg_read(UC_X86_REG_EIP))))


def initializer(game):
    raw, le, objs = load_verified_exe(game)
    bases = {1: BASE, 2: 0, 3: L3}
    code = bytearray(objs[0]["payload"])
    for f in extract_le1_fixups(raw, le, objs, 0, len(code)):
        struct.pack_into("<I", code, f.site, bases[f.target_obj] + f.target_off)
    data = bytearray(objs[2]["payload"])
    for site, obj, target in extract_le3_fixups(raw, le, objs):
        struct.pack_into("<I", data, site, bases[obj] + target)

    def initialize(cpu, case):
        cpu.mem_write(0, bytes(0xA000))
        cpu.mem_write(0, objs[1]["payload"])
        cpu.mem_write(L3, bytes(data))
        cpu.mem_write(BASE, bytes(code))
        # Explicit fresh runtime workspace, as in G16; 285E preserves its counter gaps.
        cpu.mem_write(FS, bytes(0x1000))
        for a, value in [(0x696, 0x30000), (0x64C, 0x33000), (0x69E, FS), (0x1CAD, 0)]:
            cpu.mem_write(a, struct.pack("<I", value))
        cpu.mem_write(0x1EC5, bytes([case["map"]]))
        cpu.mem_write(0x1972, bytes([case.get("player", 0)]))
        for a in [0x908D, 0x9090, 0x9092]:
            cpu.mem_write(L3 + a, b"\0")
        ldt = GDT + 0x1000
        sel = ldt_selector(3, 3)
        cpu.mem_write(GDT + 0x20, make_descriptor(ldt, 0xFFF, 0x82, 0))
        cpu.reg_write(UC_X86_REG_GDTR, (0, GDT, 0xFFF, 0))
        cpu.reg_write(UC_X86_REG_LDTR, (0x20, ldt, 0xFFF, 0x82))
        descriptor = [0, 0]

        def dpmi(uc, number, _):
            ax = uc.reg_read(UC_X86_REG_EAX) & 65535
            if number != 0x31 or ax not in (0, 7, 8):
                raise ValueError(("Bootstrap interrupt", number, ax))
            if ax == 0:
                uc.reg_write(UC_X86_REG_EAX, sel)
            else:
                value = ((uc.reg_read(UC_X86_REG_ECX) & 65535) << 16) | (uc.reg_read(UC_X86_REG_EDX) & 65535)
                descriptor[0 if ax == 7 else 1] = value
            uc.mem_write(ldt + (sel >> 3) * 8, make_descriptor(*descriptor, 0xF2, 0x40))
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)

        hook = cpu.hook_add(UC_HOOK_INTR, dpmi)
        run(cpu, 0x285E)
        cpu.hook_del(hook)

    return initialize
