"""C82. One persistent worker from the first wait through the timber grant."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP
from verify_campaign_marks import BASE, STOP, machine


def run(game, army, mutation=None):
    cpu = machine(game)
    w = cpu.mem_write
    kind = 15 if army == 1 else 10
    w(0x30000, (game / f'ARMY__0{army}.DAT').read_bytes()[2:])
    w(0x40000, (game / f'ARMY__0{army}.WRK').read_bytes())
    w(0x6ce + army*86, struct.pack('<IBI', 0x30000, 0, 0x40000))
    template = 0x30000 + kind*171
    w(0x1c49, struct.pack('<I', template))
    w(template+0x48, bytes([250, 1, 3, 5, 3, 2, 2]))
    w(template+0x75, b'\x04')
    w(0x4d, struct.pack('<I', 0x7000))
    w(0x109, struct.pack('<I', 0x7010))
    w(0x7000, b'\xc3')
    w(0x7010, b'\xb8\x4d\0\0\0\xc3')
    events = bytearray()

    def record(_, address, size, user):
        events.append(1 if address == BASE+0x9727 else 2)

    for proc in [0x9727, 0xcfac]:
        w(BASE+proc, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, record, begin=BASE+proc, end=BASE+proc)
    r = bytearray(80)
    r[0], r[3], r[14], r[20], r[25], r[37] = army, 1, kind, 0x93, 25, 17
    struct.pack_into('<II', r, 4, 208, 240)
    r[50:53] = bytes([7, 7, 0xdf])
    w(0x20000, bytes(r))
    # The closer castle must not be chosen instead of the lumbermill.
    w(0x6aa, struct.pack('<I', 0x20000))
    if army == 1:
        w(0x6ce+2*86, struct.pack('<I', 0x50000))
    w(0x50000, (game / 'ARMY__02.DAT').read_bytes()[2:])
    w(0x983+0xf5, struct.pack('<I', 0x14a))
    w(0x988+0xf5, struct.pack('<I', 0x100))
    for i, kind in enumerate((2, 4)):
        building = bytearray(37)
        building[0], building[3], building[14], building[25] = 2, 1, kind, 100
        struct.pack_into('<II', building, 4, 240+96*i, 240)
        struct.pack_into('<I', building, 16, 37)
        w(0x20100+37*i, bytes(building))
    frames = []
    for tick in range(700):
        events.clear()
        if tick == 100 and mutation is not None:
            p = 0x20000 + mutation
            w(p, bytes([cpu.mem_read(p, 1)[0] ^ 1]))
        idle = cpu.mem_read(0x2002d, 1)[0] == 0
        finished = idle and not cpu.mem_read(0x20034, 1)[0] & 31
        for entry in ([0x8585] if idle else []) + ([] if finished else [0x9210]):
            w(0x80000, struct.pack('<I', STOP))
            cpu.reg_write(UC_X86_REG_ESI, 0x20000)
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE+entry, STOP, count=600)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP:
                raise ValueError((tick, entry))
        if finished:
            cpu.reg_write(UC_X86_REG_ESI, 0x20000)
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.reg_write(UC_X86_REG_EAX, 0x200)
            cpu.reg_write(UC_X86_REG_EBX, 0xf00)
            cpu.emu_start(BASE+0xc439, STOP, count=200)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP:
                raise ValueError('Receiver search failed')
            events.extend(struct.pack('<I', cpu.reg_read(UC_X86_REG_EDI)))
        frames.append(hashlib.sha256(cpu.mem_read(0x20000, 80)+events).hexdigest())
        if finished:
            return frames
    raise ValueError('Worker did not complete the load')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    result = [run(args.game, a) for a in (1, 2)]
    for offset in (4, 0x14, 0x15, 0x34):
        changed = run(args.game, 2, offset)
        if changed[:100] != result[1][:100] or changed[100] == result[1][100]:
            raise ValueError(offset)
    print([len(frames) for frames in result])
    args.fixture.write_text(json.dumps(result, indent=2)+'\n')
