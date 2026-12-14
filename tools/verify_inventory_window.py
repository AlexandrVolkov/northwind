"""C51: EPI participant inventory widgets, target commands, sight ball and D1BA movement."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_ECX as CX,
    UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI, UC_X86_REG_EDI as DI, UC_X86_REG_ESP as SP,
    UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FLAGS)
from analyze_executable import read_le_objects, INNER_MZ
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine

PANEL, OBJ = 0x30000, 0x40400


def generate(game):
    cpu = machine(game)
    objects = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1]
    ds = objects[2]['payload']
    widgets = {}
    for name, offset, handler in [('panel', 0x4677, 0x12676), ('item', 0x4695, 0x12729), ('hint', 0x46bc, 0x127ad)]:
        raw = ds[offset:offset+30]
        if int.from_bytes(raw[12:16], 'little') != handler:
            raise ValueError(name)
        widgets[name] = dict(offset=offset, handler=handler, raw_hex=raw.hex())
    export = dict(source_sha256=EXE_SHA256, widgets=widgets)
    w, read, reg, setreg = cpu.mem_write, cpu.mem_read, cpu.reg_read, cpu.reg_write

    def put(addr, *words):
        w(addr, struct.pack('<'+'I'*len(words), *words))

    def run(entry, end=STOP):
        setreg(SP, 0x8000)
        setreg(FLAGS, 2)
        cpu.emu_start(BASE+entry, end, count=20000)
        if reg(IP) != end:
            raise ValueError((hex(entry), hex(reg(IP))))

    def hook(uc, addr, size, _):
        a = addr-BASE
        if a == 0xdf7e:
            target = reg(DI)+30
            w(target, ds[0x4695:0x46b3])
            setreg(DI, target)
        elif a == 0xa4a9:
            calls.append(reg(AX)&255)
        elif a == 0x4442:
            calls.extend(struct.pack('<IIB', reg(AX), reg(BX), reg(CX)&255))
        elif a == 0x43b0:
            calls.extend(struct.pack('<I', reg(AX)))
        elif a == 0x43b7:
            calls.extend(struct.pack('<I', reg(DX)))
        elif addr == 0x70000:
            calls.extend(bytes([reg(BX)&255, reg(BX)>>8 & 255, reg(DX)&255]))
            calls.extend(read(reg(SI)+15, 6))

    for addr in [BASE+a for a in (0xdf7e, 0xdee4, 0xa4a9, 0x4442, 0x43b0, 0x43b7)]+[0x70000]:
        w(addr, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, hook, begin=addr, end=addr)
    put(0x8000, STOP)
    put(0x6aa, 0x40000)
    w(0x19c7, objects[1]['payload'][0x19c7:0x19d7])
    w(0x4191, ds[0x4191:0x4191+36*25])
    for item in range(36):
        put(0x4195+item*25, 0x70000)
    hashes = {}
    for stage in ['window', 'click', 'aim', 'sight', 'transfer']:
        digest = hashlib.sha256()
        for i in range(256):
            calls = bytearray()
            owner = i%3
            inventory = 0x97a+245*owner+205
            w(0x1972, bytes([owner]))
            w(inventory, bytes(20))
            w(2, bytes(20))
            if stage == 'window':
                w(inventory, bytes((i+j)%35+1 if (7*j)%20 < i%21 else 0 for j in range(20)))
                w(PANEL, ds[0x4677:0x4695])
                setreg(DI, PANEL)
                run(0x125ce)
                w(2, b'\x0b')
                w(PANEL+3, bytes([i%2]))
                w(PANEL+29, bytes([(i%15-7)&255]))
                w(0x19e7, bytes([i//3%4]))
                put(0x1951, [1, 200, 460][i%3])
                setreg(SI, PANEL)
                run(0x12676)
                calls.extend(read(PANEL, 30*(1+i%21)))
            elif stage in ('click', 'aim'):
                code = i%35+1 if stage == 'click' else [16, 19, 31, 35][i%4]
                mode = ds[0x419e+code*25]
                if i%7:
                    w(inventory+i%20, bytes([code]))
                w(2, bytes([11 if stage == 'click' else mode+11]))
                w(0x4190, bytes([code]))
                w(0x12, b'\x77')
                w(0x19c2, b'\0')
                w(0x1946, bytes(4))
                w(0x1965, bytes(4))
                setreg(CX, 0x1234)
                setreg(DI, 0x40500)
                if stage == 'click':
                    w(PANEL+2, bytes([code]))
                    setreg(SI, PANEL)
                    run(0x12773)
                else:
                    w(4, bytes([[0, 1, 9, 16, 17, 25][i//4%6]]))
                    put(5, OBJ if i%5 else 0)
                    w(13, bytes([8 if i%11 == 0 else 0]))
                    put(0x1c35, int(i%13 == 0))
                    put(0x1955, i*5, i*9)
                    run(0x55e0 if mode == 1 else 0x5679)
                for p, n in [(2, 1), (0x12, 1), (0x19c2, 1), (0x1946, 4), (0x1965, 4)]:
                    calls.extend(read(p, n))
            elif stage == 'sight':
                put(0x4195+16*25, BASE+0x1205c)
                w(inventory+3, b'\x10')
                w(0x4191+16*25+14, bytes([i%11]))
                put(0x18da, 0x50000, 23, 19)
                w(0x50000, b'\xff'*(23*19))
                setreg(AX, owner*256+16)
                setreg(CX, i%23+256*(i*7%19))
                setreg(DI, OBJ)
                run(0x124fd)
                calls.extend(read(0x50000, 23*19)+read(inventory+3, 1)+read(0x4191+16*25+14, 1))
            else:
                put(0x6ce, 0x60000)
                put(0x60040, [0, 8, 0x40000, 0x100000, 0x8000, 1][i%6])
                put(0x6b6, 0x50000)
                w(0x50000, bytes(128))
                w(OBJ, bytes(64))
                put(OBJ+4, 512, 416)
                w(OBJ+13, bytes([i%3]))
                w(OBJ+36, bytes([255, (i//4%8)*8]))
                put(OBJ+40, 0xffffffff if i%7 == 0 else 128)
                w(OBJ+44, bytes([i%32, 0x12 if i%5 else 1]))
                setreg(SI, OBJ)
                run(0xd1ba, BASE+0xd1cf)
                calls.extend(read(OBJ, 64)+read(0x50040, 1))
            digest.update(calls)
        hashes[stage] = digest.hexdigest()
    return export, dict(source_sha256=EXE_SHA256, cases=256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--widgets', type=Path, required=True)
    args = parser.parse_args()
    for path, value in zip([args.widgets, args.fixture], generate(args.game)):
        path.write_text(json.dumps(value, indent=2)+'\n')
