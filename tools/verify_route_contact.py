"""C73. Run 7FA7, storage, release, BB26 and both footprint writers. Only search and admission are scripted."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
    UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP
from analyze_executable import read_le_objects, INNER_MZ

ACTOR, VICTIM, PLANES, ROUTES = 0x20100, 0x20200, 0x30000, 0x40000


def generate(game):
    cpu = machine(game)
    w, read, reg, put = cpu.mem_write, cpu.mem_read, cpu.reg_read, cpu.reg_write
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    w(0x19c7, ds[0x19c7:0x19d7])
    w(0x6aa, struct.pack('<I', 0x20000))
    w(0x6b6, struct.pack('<I', ROUTES))
    w(0x18ce, struct.pack('<6I', PLANES, PLANES+256, PLANES+512, 0, 8, 8))
    w(0x1c49, struct.pack('<I', 0x50000))
    def service(uc, addr, *_):
        nonlocal probes
        # Observe the plane while the actor is removed.
        digest.update(read(PLANES, 768))
        if addr == BASE+0x73f5:
            digest.update(b'S')
            w(0x2730, struct.pack('<I', 0xffffffff if mode == 5 else 0x51000))
        else:
            digest.update(bytes([reg(AX)&255]))
            code = {1:1, 2:2, 3:3, 6:255, 7:255 if not probes else 0, 11:7, 12:3}.get(mode, 0)
            put(BX, code)
            put(CX, PLANES+layer*256+4*(2*8+2))
            probes += 1
    for addr in [0x73f5, 0x7c63]:
        w(BASE+addr, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+addr, end=BASE+addr)
    hashes = []
    for mode in range(16):
        digest = hashlib.sha256()
        for i in range(128):
            layer, owner = i%3, i%2
            fw, fh = 1+i//8%2, 1+i//16%2
            w(0x273f, bytes([fw, fh, 0, 0]))
            w(0x50003, bytes([fw, fh]))
            w(0x525, bytes([4 if mode == 8 else 6, 4]))
            w(0x1c61, bytes([0 if mode == 4 else 1+i%3]))
            w(0x51000, bytes([8, 0, 0, 0]) if mode == 10 else bytes([(i+1)%8, 4, 8, 0, 0, 0]))
            w(PLANES, struct.pack('<I', 0 if mode == 12 else 512)*192)
            for row in range(fh):
                w(PLANES+layer*256+4*((4-fh//2+row)*8+4-fw//2), struct.pack('<I', 256)*fw)
            victim = bytearray(64)
            victim[23], victim[25] = i*13&255, [0, 1, 127, 128][i//8%4]
            w(VICTIM, bytes(victim))
            cursor = owner*16384+i//32%2
            pool = bytearray(16384)
            if mode != 9:
                pool[::64] = bytes([255])*256
            if mode in (4, 5, 9, 10, 13):
                cursor = 0xffffffff
            else:
                pool[owner*8192] = (8 if mode in (8, 14) else i%8) << (4*(cursor&1))
            w(ROUTES, bytes(pool))
            actor = bytearray(64)
            actor[3], actor[4], actor[8], actor[13], actor[37] = owner, 128, 128, layer, i
            struct.pack_into('<I', actor, 40, cursor)
            w(ACTOR, bytes(actor))
            w(0x80000, struct.pack('<I', STOP))
            probes = 0
            put(SP, 0x80000)
            put(SI, ACTOR)
            cpu.emu_start(BASE+(0x80a5 if mode == 15 else 0x7fa7), STOP, count=6000)
            if reg(IP) != STOP:
                raise ValueError((mode, i))
            digest.update(read(ACTOR, 64)+read(VICTIM, 64)+read(PLANES, 768)+read(ROUTES, 16384))
            digest.update(read(0x1c61, 1)+bytes([reg(AX)>>8&255, 0 if mode == 15 else reg(AX)&255]))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
