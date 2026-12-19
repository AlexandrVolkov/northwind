"""C77. Track LE:3 ED20 through player selection and squad lookup."""
import argparse
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDI,
                               UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
from analyze_executable import INNER_MZ, read_le_objects
from music_source import checked_fixup
from verify_campaign_marks import BASE, machine


def check(game):
    cpu = machine(game)
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    def read(at):
        return struct.unpack('<I', cpu.mem_read(at, 4))[0]

    for site, target in [(0x454b, 0x1972), (0x4553, 0x6ba), (0x4770, 0x1c87),
                         (0x4def, 0x1c87), (0x11963, 0x6ba), (0x1e81d, 0x97a)]:
        checked_fixup(raw, le, site, 2, target)
    for site, target in [(0x4558, 0xed20), (0x4de3, 0xed20), (0x4764, 0xed20), (0x116fb, 0xed2d),
                         (0x11701, 0xed20), (0x11968, 0xed20), (0x1e80a, 0xed20),
                         (0x1e811, 0xed2c), (0x1e822, 0xed2d)]:
        checked_fixup(raw, le, site, 3, target)
        put(BASE+site, shift+target)

    def execute(entry, stop):
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+entry, BASE+stop, count=1000)
        return cpu.reg_read(UC_X86_REG_EIP)-BASE

    # Stop before the squad handler or at the common exit, independently of the prediction.
    hook = cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(),
                        begin=BASE+0x4782, end=BASE+0x4782)
    slot = shift+0xed20
    count = 0
    for owner in range(8):
        base = 0x30000+owner*13
        player = base+owner*0x1a35
        put(0x6ba, base)
        w(0x1972, bytes([owner]))
        w(0x70003, bytes([owner]))
        w(player, bytes([owner]))
        for entry, stop, source in ((0x11956, 0x1196c, 0x70000), (0x116f9, 0x11705, player),
                                    (0x1e808, 0x1e826, player), (0x4543, 0x455c, 0)):
            put(slot, 0)
            put(shift+0xed2d, 0)
            cpu.reg_write(UC_X86_REG_ESI, source)
            cpu.reg_write(UC_X86_REG_ECX, 0x55667788)
            if execute(entry, stop) != stop or read(slot) != player:
                raise ValueError(f'Participant pointer {entry:X}')
            if entry == 0x116f9 and read(shift+0xed2d) != 0x55667788:
                raise ValueError('Saved context')
            if entry == 0x1e808 and (read(shift+0xed2d) != 0x97a+245*owner or
                                     cpu.mem_read(shift+0xed2c, 1)[0] != owner):
                raise ValueError('Participant context')
        squads = player+0x9df
        for ids in ([], [0], [1, 37, 255], [37, 1, 37], list(range(1, 33))):
            w(squads, bytes([len(ids)]))
            for i, number in enumerate(ids):
                w(squads+2+i*82, bytes([number]))
            for number in (0, 1, 2, 32, 37, 254, 255):
                w(0x1c87, bytes([number]))
                cpu.reg_write(UC_X86_REG_ECX, 0x12345678)
                found = number != 0 and number in ids
                stop = execute(0x4761, 0x4938)
                if stop != (0x4782 if found else 0x4938) or cpu.reg_read(UC_X86_REG_ECX) != 0x12345678:
                    raise ValueError('Squad branch')
                if found and (cpu.reg_read(UC_X86_REG_EDI) != squads+1+ids.index(number)*82 or
                              cpu.reg_read(UC_X86_REG_EBX) & 255 != 128):
                    raise ValueError('Squad record')
                count += 1
    cpu.hook_del(hook)
    for entry in (0x4761, 0x4de0):
        for size in (0, 1, 2, 17, 50):
            for number in (0, 1, 2, 17, 49, 50, 255):
                expected = bytearray([0xa5])*0x1a35
                expected[0x9df] = size
                for i in range(size):
                    expected[0x9e1+i*82] = i+1
                w(player, bytes(expected))
                w(0x1c87, bytes([number]))
                cpu.reg_write(UC_X86_REG_ECX, 0xbeef0000 | ((size+9) << 8) | (number ^ 85))
                if 1 <= number <= size:
                    at = 0x9e0+(number-1)*82
                    expected[at+2] = 1
                    expected[at+4:at+6] = bytes([128, 0])
                    expected[at+13:at+15] = bytes([number ^ 85, size+9])
                if execute(entry, 0x4938) != 0x4938 or cpu.mem_read(player, len(expected)) != expected:
                    raise ValueError(f'Squad move {entry:X}')
                count += 1
    return count


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game))
