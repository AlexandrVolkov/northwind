"""C50: exercise the actual FS handlers on small synthetic building worlds."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
    UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI, UC_X86_REG_EDI as DI, UC_X86_REG_EFLAGS as FLAGS,
    UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from analyze_executable import fs_initializers
from verify_campaign_marks import BASE, EXE_SHA256, machine

SLOTS = {0x1d: 0x81d9, 0x19: 0x9727, 0x19f: 0xb319, 0x197: 0x12588, 0x51: 0xafdb}
OBJ, DAT, POOL, RET = 0x20800, 0x30000, 0x40000, 0x60000


def generate(game):
    cpu = machine(game)
    fs = {e['fs_slot']: e['target_offset'] for e in fs_initializers(cpu.mem_read(BASE, 0x2cd7))}
    if any(fs[k] != v for k, v in SLOTS.items()):
        raise ValueError('FS map changed')
    w, read, reg, setreg = cpu.mem_write, cpu.mem_read, cpu.reg_read, cpu.reg_write

    def put(addr, *words):
        w(addr, struct.pack('<'+'I'*len(words), *words))

    def log(*values):
        trace.extend(struct.pack('<'+'I'*len(values), *values))

    def flags(z, cf=False):
        setreg(FLAGS, (reg(FLAGS) & ~65) | (64 if z else 0) | int(cf))

    def service(uc, addr, size, _):
        a = addr-BASE
        if addr == 0x70000:
            log(reg(BX), reg(CX), reg(DX), reg(DI), reg(SI))
        elif a == 0xd1ba:
            log(reg(SI)-0x20000, reg(AX)&255)
        elif a == 0x12546:
            log(reg(AX)&255, reg(AX)>>8 & 255, reg(CX)&255, reg(CX)>>8 & 255)
            flags(reg(AX)%2 == 0)
        elif a == 0xad5f:
            log(a, reg(AX)&255, reg(AX)>>8 & 255, reg(CX), reg(DX))
            flags(i%5 != 1)
        elif a == 0xa758:
            log(a, reg(AX)&255, reg(AX)>>8 & 255, reg(BX)&255, reg(BX)>>8 & 255, reg(CX), reg(DX))
            setreg(DI, 0x50000)
            flags(i%5 != 2)
        elif a == 0x43e5:
            log(a, *read(reg(SI)+0x14, 1), *read(reg(SI)+0x19, 2))
        elif a == 0xa6ae:
            log(a, reg(AX)&255, reg(AX)>>8 & 255)
        elif a == 0xd453:
            log(a, reg(SI))

    def stub(address):
        w(address, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=address, end=address)

    stub(0x70000)
    for addr in (0xd1ba, 0x12546, 0xad5f, 0xa758, 0xa6ae, 0xd453):
        stub(BASE+addr)

    results = {}
    for slot in SLOTS:
        if slot == 0x51:
            stub(BASE+0x43e5)  # real registration in 81D9 above
            cpu.ctl_flush_tb()
        hashes = []
        for i in range(48):
            trace = bytearray()
            owner = i%9
            part = 0x97a+245*owner
            w(part, bytes(245))
            w(OBJ, bytes(64))
            w(DAT, bytes(171*10))
            w(OBJ+3, bytes([owner]))
            put(0x6aa, 0x20000)
            put(0x6ce, DAT)
            put(0x8000, RET, i, i+1, i+2)
            setreg(SP, 0x8000)
            setreg(SI, OBJ)
            setreg(FLAGS, 2)
            if slot == 0x1d:
                put(0x18de, 19, 13)
                put(0x18da, 0x50000)
                put(0x18ce+4*(i%3), POOL)
                put(0x18ee, 0x51000)
                put(0x18fe, 0x52000)
                w(POOL, bytes(247*4))
                w(0x50000, b'\xff'*247)
                x, y = 1+i%17, 1+i%11
                put(OBJ+4, x*32+11, y*32+24)
                w(OBJ+13, bytes([i%3]))
                w(OBJ+22, bytes([39+i%2]))
                w(DAT+3, bytes([1+i%3, 1+i//3%3]))
                w(DAT+0x47, bytes([i%5]))
                put(DAT+0x40, 0x40000 if i%4 == 0 else 0)
                put(0x51000+4*(19*y+x), 0x10000+i)
                put(0x52000+8*i, 0xabc000+i)
            elif slot == 0x19:
                put(0x18e6, 512, 512)
                put(0x6b2, POOL)
                put(0x19e0, POOL)
                w(POOL, bytes(0x8100))
                if i%7:
                    w(POOL+34*(i%4), b'\xff')
                for army in range(3):
                    put(0x6ca+86*army+9, 0x70000, 0x55000)
                setreg(AX, 2)
                setreg(BX, 0x11d+(i%2)*128)
                setreg(CX, 512 if i%5 == 0 else 100+i)
                setreg(DX, 512 if i%11 == 0 else 201+i)
            elif slot == 0x19f:
                w(0x6c6, bytes([9]))
                put(part+14, 0x100)
                put(part+9, 0x300)
                for j in range(8):
                    p, t = 0x20100+64*j, DAT+171*j
                    w(p, bytes(64))
                    w(p+14, bytes([j]))
                    put(p+16, 64)
                    put(p+4, (24+j)*32, i*24)
                    w(p+25, bytes([255 if j == 4 else 10]))
                    put(t+64, 8 if (i+j)%3 else 0)
                    w(t+78, bytes([255 if j == 6 else 0]))
                    w(t+70, bytes([10 if j == 5 else 1]))
            elif slot == 0x197:
                w(part+205, bytes((j+i)%8 for j in range(20)))
                setreg(AX, owner*256+i)
                setreg(CX, (i+2)*256+i)
            else:
                put(0x1c49, DAT)
                setreg(DX, 13)
                setreg(AX, 0)
                w(RET+20, bytes([2, 0, 0, 0, 3]))
                put(DAT+64, 8 if i%2 else 0)
                t = DAT+171*(2+i%2)
                w(t+3, bytes([1+i%3, 1+i//3%3]))
                w(t+119, bytes([i]))
                put(t+124, 1, 2, 3, 4)
                put(part+24, 9, 9, 9, 3 if i%5 == 0 else 9)
                put(part+44, 39+i%13)
                w(OBJ+20, b'\x83')
                w(OBJ+34, b'\x03')
                w(OBJ+41, struct.pack('<HH', 55+i, 78))
                w(OBJ+50, bytes([i, i+1]))
            cpu.emu_start(BASE+fs[slot], RET, count=20000)
            if reg(IP) != RET:
                raise ValueError((slot, i, hex(reg(IP))))
            if slot == 0x1d:
                log(reg(AX))
                trace.extend(read(POOL, 247*4)+read(0x50000, 247))
            elif slot == 0x19:
                log(reg(FLAGS)>>6 & 1)
                trace.extend(read(0x19e0, 4)+read(POOL, 136))
            elif slot == 0x197:
                trace.extend(read(part+205, 20))
            elif slot == 0x51:
                log(int.from_bytes(read(0x504, 4), 'little')-RET)
                trace.extend(read(OBJ, 64)+read(part+24, 16))
            hashes.append(hashlib.sha256(trace).hexdigest())
        results[f'{slot:X}'] = hashes
    return dict(source_sha256=EXE_SHA256, hashes=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
