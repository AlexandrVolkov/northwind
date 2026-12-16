"""C93. Execute the mission loop from 319F up to the 3221 state check."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from forestry_source import source_constants
from verify_fog_raster import BASE, FogOracle, exploration

STUBS = (0x114e8, 0x3f79, 0x390e, 0xeebb, 0x1188f, 0x11b4e, 0x12383,
         0x44c0, 0xf5ce, 0x1d616, 0x1ddcd, 0xa1d1, 0x3fa1, 0x1495c, 0xe08b,
         0x3db5, 0x3d67, 0x3df2, 0x3d40, 0x9e7d, 0xc06e, 0xc0a4, 0xaab3, 0xfec6)
FIELDS = [(0x10, 1), (0x13d, 1), (0x17f, 4), (0x19e4, 7), (0x1c4d, 3),
          (0x1ca9, 4), (0x1c61, 1), (0x908e, 1), (0x19e0, 4)]


def generate(game, militia=False, workers=False, castle=False, forest=False, settlement=False, observe=None):
    forest = forest or settlement
    castle = castle or forest
    workers = workers or castle
    militia = militia or workers
    o = FogOracle(game)
    cpu = o.cpu
    trace = []
    ai_calls = []
    cpu.hook_add(UC_HOOK_CODE, lambda *args: ai_calls.append(True),
                 begin=BASE+0x1e7ea, end=BASE+0x1e7ea)
    if militia:
        cpu.mem_write(0x297e, bytes(source_constants(game)['random_values']))
        o.put32(0x18ee, 0x31000)
        o.put32(0x18fe, 0x32000)
        cpu.mem_write(0x40000, (game/'ARMY__02.WRK').read_bytes())
        cpu.mem_write(0x52000, (game/'ARMY__02.DAT').read_bytes()[2:2+171*11])
        o.put32(0x6ca+2*86+4, 0x52000)
        o.put32(0x6ca+2*86+9, 0x40000)
        for slot, address in [(0xdd, 0x90e9), (0xe1, 0x8227), (0xed, 0x82c3)]:
            o.put32(slot, BASE+address)
    if castle:
        o.put32(0x121, BASE+0xcc7b)
        o.put32(0x41, BASE+0xc88c)
        o.put32(0x18ce, 0x33000)
    if forest:
        o.put32(0xf9, BASE+0x84aa)
        o.put32(0x32008, 1)
        for cell in (7+7*32, 9+8*32):
            o.put32(0x31000+cell*4, 1)
    external = STUBS + ((0x9727,) if forest else ())
    if settlement:
        o.put32(0x6ba, 0x72000)
        cpu.mem_write(0x6c8, b'\x01')
        cpu.mem_write(0x72000, b'\x01')
        o.put32(0x72001, 224)
        o.put32(0x7206b, 99)
        o.put32(0xa6f+24, 301, 100, 73)
        cpu.mem_write(0xa6f+0xb9, bytes([4]))
        previous = bytes(0x1a35)
    for target in external:
        cpu.mem_write(BASE+target, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, lambda u, pc, size, data: trace.append(pc-BASE),
                     begin=BASE+target, end=BASE+target)
    size = 32 if castle else 16
    o.put32(0x18da, o.MAP, size, size)
    cpu.mem_write(o.MAP, exploration(size, size, 2))
    o.put32(0x6aa, 0x60000)
    o.put32(0x6b2, 0x70000)
    o.put32(0x19e0, 0x70000)
    cpu.mem_write(0x70000, b'\xff'*34)
    cpu.mem_write(0x6c6, b'\x02')
    cpu.mem_write(0x908e, b'\xfc')
    cpu.mem_write(0x1c4f, b'\x02')
    cpu.mem_write(0x19e9, b'\xff\xfe')
    o.put32(0x1ca9, 0xfffffffe, 0xffffffff)
    pool_size = 288 if castle else 240 if workers else 128
    cpu.mem_write(0x60000, bytes(i & 255 for i in range(pool_size)))
    for owner in range(2):
        p = 0x97a+owner*245
        o.put32(p+9, owner*64)
        o.put32(p+14, owner*64)
        o.put32(p+36, 2, 3, 98, 40)
        if militia:
            stride = 103 if workers else 49
            start = 16+stride*owner
            o.put32(p+9, start+stride)
            o.put32(p+14, start)
            record = bytearray(49)
            record[0], record[3], record[16] = 2, owner, 49
            record[20], record[21] = 64, 2
            record[23], record[25], record[46] = 7+128*owner, 10, 253
            record[28] = 16+stride if owner == 0 else 16
            cpu.mem_write(0x60000+start, bytes(record))
            if workers:
                worker = bytearray(54)
                worker[0], worker[3], worker[14], worker[16] = 2, owner, 10, 54
                worker[20], worker[21], worker[25] = 0, 2, 5
                worker[26], worker[22], worker[46] = 7, 32, 240
                if forest:
                    worker[20] = 3
                    worker[50:53] = bytes((7+owner*2, 7+owner, 20))
                    worker[4:12] = struct.pack('<II', worker[50]*32-16, worker[51]*32+16)
                cpu.mem_write(0x60000+start+49, bytes(worker))
    if castle:
        building = bytearray(49)
        building[0], building[3], building[14], building[16] = 2, 1, 2, 49
        building[25] = building[26] = 127
        building[34:40] = bytes([255])*6
        building[1:3] = (0x374).to_bytes(2, 'little')
        building[4:8] = building[8:12] = (224).to_bytes(4, 'little')
        o.put32(0x97a+245+9, 271)
        cpu.mem_write(0x60000+222, bytes(building))
    fields = FIELDS + ([(0x50e, 4), (0x1c9f, 1), (0x19eb, 2)] if militia else [])
    frames = []
    states = []
    for i in range(256):
        if observe is not None:
            observe(cpu, i)
        trace.clear()
        ai_calls.clear()
        cpu.mem_write(0x19e4, bytes([(i*2)&255]))
        o.put32(0x1c35, {7: 0x4a, 16: 0x4e}.get(i, 0))
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+0x319f, BASE+0x3221, count=4000000)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x3221 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
            raise ValueError(i)
        if len(ai_calls) != 1:
            raise ValueError(f"Frame {i} saw {len(ai_calls)} AI entries")
        state = (cpu.mem_read(0x97a, 490)+cpu.mem_read(0x60000, pool_size)).hex()
        if state not in states:
            states.append(state)
        frames.append([states.index(state), ''.join(cpu.mem_read(a,n).hex() for a,n in fields),
                       hashlib.sha256(cpu.mem_read(o.FRAME, 640*480)+cpu.mem_read(0x33c,784)).hexdigest(),
                       list(trace)])
        if settlement:
            current = cpu.mem_read(0x72000, 0x1a35)
            frames[-1].append([[j, b] for j, b in enumerate(current) if previous[j] != b])
            previous = current
    return dict(states=states, frames=frames)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    p.add_argument('--militia', action='store_true')
    p.add_argument('--workers', action='store_true')
    p.add_argument('--castle', action='store_true')
    p.add_argument('--forest', action='store_true')
    p.add_argument('--settlement', action='store_true')
    args = p.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game, args.militia, args.workers, args.castle, args.forest, args.settlement), separators=(',', ':'))+'\n')
