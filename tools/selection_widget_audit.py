"""C77. Refresh and append the 4Eh selection block through the real 5716 and 63CB."""
import argparse
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_ESP, UC_X86_REG_EIP
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine
from widget_queue_audit import FIRST

OBJ, DAT = 0x30000, 0x40000


def check(game):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    w = cpu.mem_write

    def put(addr, value):
        w(addr, struct.pack('<I', value))

    w(0x4e, data[0x4e:0xcf])
    put(0x52, BASE+0x5716)
    put(0x1969, OBJ)
    # Two separated runs of mode 29, one of them a pair.
    old = [bytes([i, key])+bytes([i+70])*28 for i, key in enumerate((41, 41, 17, 41, 22, 30))]
    counts = [0, 0, 0, 0]
    for site in (0x5b4a, 0x6aa0):
        kept = [r for r in old if site == 0x6aa0 or r[1] != 0x29]
        for flags in (0x0e, 0xaf):
            for owner, maximum in enumerate((0, 1, 3, 4, 63, 100, 127, 255)):
                army, index = owner%4, owner+1
                player = 0x97a+245*owner
                template = DAT+171*index
                w(OBJ, bytes([army, 0, 0, owner]))
                w(OBJ+14, bytes([index]))
                put(0x6ce+86*army, DAT)
                w(template+5, struct.pack('<HI', 0x4300+owner, 0x930))
                w(template+0x41, bytes([flags]))
                w(template+0x45, bytes([maximum]))
                w(player+0xb8, bytes([249-owner]))
                for hp in range(256):
                    w(OBJ+25, bytes([hp]))
                    w(0, b'\x29\x01')
                    w(FIRST-1, b'\xa5'+b''.join(old)+b'\xa5'*121)
                    put(0xdce, FIRST+30*len(old))
                    w(0xdd3, b'\x00')
                    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
                    cpu.emu_start(BASE+site, BASE+site+10, count=3000)
                    if cpu.reg_read(UC_X86_REG_EIP) != BASE+site+10 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                        raise ValueError('Unexpected return')
                    block = bytearray(data[0x57:0xcf])
                    block[26] = index
                    special = flags & 15 == 15
                    name = player+0xa4 if special else template+7+0x930
                    struct.pack_into('<I', block, 48, name)
                    if special:
                        block[78:81] = bytes([64, 70, 255])
                    else:
                        block[80] = army
                    struct.pack_into('<H', block, 81, 195+249-owner if special else 0x4300+owner)
                    block[111] = maximum
                    if block[110] == hp:
                        counts[0] += 1
                    else:
                        band = 1 if hp <= maximum//4 else 2 if hp <= maximum//2 else 3
                        counts[band] += 1
                        block[90] |= 128
                        block[110] = hp
                        block[112] = (0, 0x22, 0x51, 0xb2)[band]
                    expected = b''.join(kept)+block
                    mode = b'\0\0' if site == 0x5b4a else b'\x29\x01'
                    if (cpu.mem_read(FIRST-1, len(expected)+2) != b'\xa5'+expected+b'\xa5' or
                            cpu.mem_read(0xdce, 4) != struct.pack('<I', FIRST+len(expected)) or
                            cpu.mem_read(0, 2) != mode or cpu.mem_read(0xdd3, 1) != b'\x29'):
                        raise ValueError(f'Panel mismatch {site:X}, {flags:X}, {owner}, {hp}')
    return tuple(counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(check(parser.parse_args().game))
