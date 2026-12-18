"""C90. Export DAC values and index maps, check SCN colour selection in LE:1."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from analyze_executable import INNER_MZ, read_le_objects
from campaign_missions import scenario
from verify_campaign_marks import BASE, machine
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EDI,
                               UC_X86_REG_EIP, UC_X86_REG_ESI)


def select(cpu, raw, offsets):
    def run(start, end):
        cpu.emu_start(BASE + start, BASE + end, count=64)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE + end:
            raise ValueError(hex(start))

    cpu.mem_write(0x20000, raw)
    cpu.reg_write(UC_X86_REG_EBP, 0x30000)
    cpu.mem_write(0x30000 - 9, struct.pack('<I', 0x40000))
    names = []
    for owner, offset in enumerate(offsets):
        cpu.reg_write(UC_X86_REG_ESI, 0x20000 + offset)
        cpu.reg_write(UC_X86_REG_EDI, 0x97a + owner * 0xf5)
        run(0x2f74, 0x2f94)
        name = bytes(cpu.mem_read(0x210, 13)).rstrip(b'\0').decode().upper()
        if name != f'COLOR_{raw[offset]:02}.TAB':
            raise ValueError(name)
        names.append(name)
        # Successful DOS open and read are external to the two LE fragments.
        run(0x2fa7, 0x2fb4)
        run(0x2fb6, 0x2fbd)
    for owner in reversed(range(len(names))):
        cpu.mem_write(0x30002, bytes([owner]))
        run(0x1d43c, 0x1d44a)
        if cpu.reg_read(UC_X86_REG_EAX) != 0x40000 + owner * 256:
            raise ValueError(owner)
    return names


def export(game):
    cpu = machine(game)
    _, ds, extra = [o['payload'] for o in read_le_objects(
        (game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1]]
    cpu.mem_write(0x210, ds[0x210:0x21d])
    tables = {}
    for obj, blob, positions in [(2, ds, [0x174, 0x220, 0x2d8, 0x2e4, 0x2f0]),
                                 (3, extra, [0xa01e, 0xa028, 0xa035])]:
        for pos in positions:
            name = blob[pos:].split(b'\0', 1)[0].decode().upper()
            raw = (game/name).read_bytes()
            row = dict(name_address=f'LE:{obj}:{pos:04X}', sha256=hashlib.sha256(raw).hexdigest())
            if name.endswith('.PAL') and len(raw) == 768:
                row['rgb6'] = [bytes(c >> 2 for c in raw[i:i+48]).hex() for i in range(0, 768, 48)]
            elif name.endswith('.TAB') and len(raw) == 8192:
                row['index_rows'] = [raw[i:i+256].hex() for i in range(0, 8192, 256)]
            else:
                raise ValueError(name)
            tables[name] = row
    for name in select(cpu, bytes(range(1, 11)), range(10)):
        raw = (game/name).read_bytes()
        if len(raw) != 256 or raw[:240] != bytes(range(240)):
            raise ValueError(name)
        tables[name] = dict(name_address='LE:2:0210', sha256=hashlib.sha256(raw).hexdigest(),
                            tail_f0=raw[240:].hex())
    owners = {}
    for path in sorted(game.glob('*.SCN')):
        raw = path.read_bytes()
        names = select(cpu, raw, [p['offset'] for p in scenario(raw)['participants']])
        if not set(names) <= tables.keys():
            raise ValueError(path)
        owners[path.name] = names
    return dict(pointer='DS:097B + F5h * owner', selector='LE:1:1D444',
                fog='[DS:19F6] + 700h + 100h * weight', tables=tables, owners=owners)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(export(parser.parse_args().game), indent=2))
