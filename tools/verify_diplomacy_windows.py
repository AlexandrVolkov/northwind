"""C36. Extract offer flags and variant offsets, replay the four diplomacy panels."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_EDX,
                               UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EFLAGS)
from verify_campaign_marks import BASE, EXE_SHA256, machine, run
from analyze_executable import INNER_MZ, read_le_objects

TABLE, STATS, WIDGET = 0x20000, 0x40000, 0x70000
TEMPLATES = (0x3c01, 0x3c1f, 0x3c3d, 0x3c5b, 0x3c79, 0x3c97, 0x3cb3)


def extract(ds):
    rows = []
    for kind in range(0x91):
        p = 0xefb + 19*kind
        offset = struct.unpack_from('<I', ds, p)[0]
        variants = []
        if offset:
            start = offset+1
            for _ in range(ds[offset]):
                end = ds.index(255, start, 0x3b27)
                variants.append(dict(offset=start, text=ds[start:end].decode('cp866')))
                start = end+1
        rows.append(dict(flags=ds[p+16], replies=list(ds[p+17:p+19]), variants=variants))
    return dict(source_sha256=EXE_SHA256, types=rows)


def gate(cpu):
    digest = hashlib.sha256()

    def service(cpu, address, size, data):
        value = cpu.reg_read(UC_X86_REG_EAX)
        if address == BASE+0x1ead8:
            digest.update(bytes([value]))
            cpu.reg_write(UC_X86_REG_EDX, STATS+value*0x1a35)
        elif address == BASE+0x111c5:
            digest.update(bytes([value]))
            flags = cpu.reg_read(UC_X86_REG_EFLAGS)
            cpu.reg_write(UC_X86_REG_EFLAGS, (flags & ~64) | (64 if i % 2 else 0))
        else:
            assert cpu.reg_read(UC_X86_REG_ESI) == 0x3b27
            digest.update(b'Y')

    for addr in (0x1ead8, 0x111c5, 0xdee4):
        cpu.mem_write(BASE+addr, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+addr, end=BASE+addr)
    for i in range(300):
        cpu.mem_write(0, bytes([i % 3]))
        cpu.mem_write(0x1c35, struct.pack('<H', 0x3a if i % 5 else 0))
        for j in range(16):
            cpu.mem_write(0xa33+j, bytes([int((j+i) % 4 == 0 and i % 7 != 0)]))
            score = 1999 + int(j <= i % 16)
            cpu.mem_write(STATS+j*0x1a35+0x19f1, struct.pack('<I', score))
        run(cpu, 0xebd8, 0, 0, 0)
        digest.update(b'.')
    return digest.hexdigest()


def generate(cpu, ds):
    # LE:3 must not alias LE:2 participant state. Relocate only the eight type
    # references, and the pointers to variant strings in the local test image.
    table = bytearray(ds[:0x3b27])
    for i in range(145):
        p = 0xefb+19*i
        off = struct.unpack_from('<I', table, p)[0]
        if off:
            struct.pack_into('<I', table, p, TABLE+off)
    cpu.mem_write(TABLE, bytes(table))
    for pos in (0xe76c, 0xe7a1, 0xe89d, 0xe8d2, 0xe93a, 0xea2f, 0xea35, 0xea76):
        off = struct.unpack('<I', cpu.mem_read(BASE+pos, 4))[0]
        if off not in (0xefb, 0xf0b, 0xf0c):
            raise ValueError(hex(pos))
        cpu.mem_write(BASE+pos, struct.pack('<I', TABLE+off))

    def service(cpu, address, size, data):
        nonlocal draw, random_calls, closed
        reg = cpu.reg_read
        addr = address-BASE
        if addr == 0xdf7e:
            template = reg(UC_X86_REG_ESI)
            assert template in TEMPLATES
            dest = WIDGET + len(draw)*30
            draw.append(template)
            # Compare every changed byte with a blank widget, retaining its real callback.
            cpu.mem_write(dest, bytes(12) + ds[template+12:template+16] + bytes(14))
            cpu.reg_write(UC_X86_REG_EDI, dest)
        elif addr == 0x1ead8:
            cpu.reg_write(UC_X86_REG_EDX, STATS + (reg(UC_X86_REG_EAX) & 255)*0x1a35)
        elif addr == 0x9e69:
            cpu.reg_write(UC_X86_REG_EAX, (i*17+random_calls*83) & 255)
            random_calls += 1
        elif addr in (0x7012, 0x704f):
            pointer = reg(UC_X86_REG_ESI)
            if pointer >= TABLE:
                pointer -= TABLE
            if addr == 0x7012:
                cpu.reg_write(UC_X86_REG_EBX, pointer % 181 + 10)
            else:
                cpu.reg_write(UC_X86_REG_EAX, pointer % 13 + 8)
        elif addr == 0xe5e6:
            closed = True

    for addr in (0xf781, 0xdf7e, 0x1ead8, 0x9e69, 0x7012, 0x704f, 0xe5e6):
        cpu.mem_write(BASE+addr, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, service, begin=BASE+addr, end=BASE+addr)
    hashes = {}
    for entry in (0xe65b, 0xe717, 0xe81a, 0xe9f0):
        digest = hashlib.sha256()
        for i in range(300):
            draw, random_calls, closed = [], 0, False
            count = 2+i%10 if entry == 0xe65b else 2
            cpu.mem_write(0, bytes(0x3000))
            cpu.mem_write(0x6ba, struct.pack('<I', STATS))
            cpu.mem_write(0x6c6, bytes([count]))
            cpu.mem_write(0xdd4, b'\x01')
            for j in range(count):
                part = 0x97a + 245*j
                cpu.mem_write(part+184, bytes([(i+j)%13, (i+j)%3]))
                cpu.mem_write(0x97a+185+j, bytes([1+(i+j)%2 if i%5 or j == 1 else 0]))
                base = STATS+j*0x1a35
                cpu.mem_write(base+5, bytes([(i//2)%2]))
                cpu.mem_write(base+0x19f1, struct.pack('<I', (1999, 2000, 3500, 5000)[(i+j)%4]))
            if entry != 0xe65b:
                for j in range(8):
                    kind = (0, 1, 5, 6, 10, 16, 17, 255)[(i+j)%8]
                    for owner in range(2):
                        slot = 0x9ae + 245*owner + 14*j
                        cpu.mem_write(slot, bytes([kind]) + bytes(8) + bytes([(i//3+j+owner)%2]))
            run(cpu, entry, 0x100 | (0, 5, 6, 10, 16, 17)[i%6], 0, 0)
            digest.update(struct.pack('<4I', cpu.mem_read(0, 1)[0], closed, random_calls, len(draw)))
            for n, template in enumerate(draw):
                widget = cpu.mem_read(WIDGET+30*n, 30)
                if template >= 0x3c5b:
                    ptr = struct.unpack_from('<I', widget, 18)[0]
                    struct.pack_into('<I', widget, 18, ptr-TABLE)
                digest.update(struct.pack('<I', template))
                digest.update(widget)
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, count=300, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    cpu = machine(args.game)
    ds = read_le_objects((args.game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    result = generate(cpu, ds)
    result['hashes']['EBD8'] = gate(machine(args.game))
    args.fixture.write_text(json.dumps(result, indent=2) + '\n')
    args.data.write_text(json.dumps(extract(ds), ensure_ascii=False, indent=2) + '\n')
