"""C95. Direct 1E7EA calls, with no patched instructions or stubbed callees."""
import argparse
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, machine
from forestry_source import source_constants

AI, POOL, ME = 0x72000, 0x60000, 0xa6f


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(p, *values):
        w(p, struct.pack(f'<{len(values)}I', *values))

    put(0x6ba, AI)
    put(0x6aa, POOL)
    put(0x6ce+2*86, 0x52000)
    put(0x18da, 0x30000, 32, 32)
    w(0x30000, bytes(range(256))*4)
    w(0x52000, (game/'ARMY__02.DAT').read_bytes()[2:2+171*11])
    w(0x6c6, bytes([2,0,1]))
    w(0x1c4e, bytes([1]))
    w(AI, bytes([1]))
    w(AI+0x1a34, bytes([1]))
    w(ME+0xb9, bytes([4]))
    put(ME+24, 301, 100, 73, 8)
    put(0x97a+14, 64)
    put(0x97a+9, 128)
    put(ME+14, 128)
    put(ME+9, 320)
    for j, kind in enumerate((0, 2, 10, 10)):
        p = POOL+64+j*64
        w(p, bytes([2,0,0,int(j>0)]))
        put(p+4, 80+32*j, 144)
        w(p+14, bytes([kind,2]))
        put(p+16, 64)
        w(p+25, bytes([110 if j == 1 else 5]))
    tree = bytearray(53)
    for offset, ident in [(0,3), (18,7)]:
        tree[offset:offset+2] = bytes([1, ident])
        tree[offset+15:offset+18] = bytes([1,2,9])
    tree[36:39] = bytes([2,9,2])
    tree[52] = 255
    put(0x6df+2*86+4, 0x40000)
    w(0x40000, bytes(tree))
    for j in range(20):
        for table in (0x34f,0x83b):
            w(AI+table+21*j, bytes([255]))
    rng = bytes(source_constants(game)['random_values'])
    w(0x297e, rng)
    w(0x19eb, bytes([250]))
    calls = []

    def capture(uc, pc, *_):
        i = (pc-BASE-0x9e41)//20
        index = uc.mem_read(0x19eb+i, 1)[0]
        caller = int.from_bytes(uc.mem_read(uc.reg_read(UC_X86_REG_ESP), 4),'little')-BASE-5
        calls.append([pc-BASE, caller, index, rng[index]])

    for addr in (0x9e41,0x9e55,0x9e69):
        cpu.hook_add(UC_HOOK_CODE, capture, begin=BASE+addr, end=BASE+addr)
    frames = []
    previous = bytes(0x1a35+490+256)
    for i in range(384):
        w(AI+0x1a14, bytes([1 if i < 192 else 2]))
        if i%23 == 0:
            w(AI+0x83b, bytes([2]))
            w(AI+0x843, bytes([2,9,2]))
        calls.clear()
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+0x1e7ea, STOP, count=200000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(i)
        current = cpu.mem_read(AI,0x1a35)+cpu.mem_read(0x97a,490)+cpu.mem_read(POOL+64,256)
        frames.append([[[p, b] for p,b in enumerate(current) if previous[p] != b],
                       list(current[-236::64]), calls.copy()])
        previous = current
    return dict(frames=frames, tree=tree.hex(), rng=rng.hex())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':'))+'\n')
