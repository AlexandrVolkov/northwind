"""C32. Run the map handlers with real hit tests and placement, recording graphics calls."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI
from verify_campaign_marks import BASE, SUMMARY, EXE_SHA256, machine, run


def generate(game):
    cpu = machine(game)
    calls = bytearray()
    sprite = None

    def trace(cpu, address, size, data):
        nonlocal sprite
        service = address - BASE
        a, b, c, d, s = (cpu.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX,
                         UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI))
        if service == 0x1e133:
            sprite = a
            return
        if service == 0x1b31f:
            cpu.reg_write(UC_X86_REG_ECX, (s % 97) + 7)
        if service == 0x1b2c9:
            cpu.reg_write(UC_X86_REG_EAX, (s % 97) + 7)
            cpu.reg_write(UC_X86_REG_EBX, d)
        if service in (0x186c6, 0x186f7, 0x1e098):
            args = a, b, c, d, {0x186c6: s, 0x186f7: 0, 0x1e098: sprite}[service]
        elif service in (0x1b31f, 0x1ae0c):
            args = 0, 0, 0, 0, s if service == 0x1b31f else SUMMARY
        else:
            args = c, d, 0, 0, a if service == 0x1b301 else s
        calls.extend(struct.pack('<6I', service, *args))

    for addr in (0x186c6, 0x186f7, 0x1b2e5, 0x1ae0c, 0x1e133, 0x1e098, 0x1b31f, 0x1b2c9, 0x1b301):
        cpu.mem_write(BASE + addr, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, trace, begin=BASE + addr, end=BASE + addr)
    hashes = {}
    for entry in (0x1a8d1, 0x1a901, 0x1aa12):
        digest = hashlib.sha256()
        for i in range(300):
            mode = (0, 1, 1, 2, 2, 1)[i % 6]
            flags = (0, 1, 128, 129, 0x7f, 0xfe)[(i // 6) % 6]
            x, y = i * 71 % 640, i * 43 % 480
            w, h = (16, 19, 24)[i % 3], (16, 22)[i % 2]
            mx, my = ((x, y), (x - w // 2, y), (0, 0), (x + 1, y + 1),
                      (x, y + 9), (x + 90, y + 70), (x, y))[i % 7]
            record = bytearray((i * 37 + j * 17) & 255 for j in range(88))
            struct.pack_into('<8I', record, 0, x, y, w, h, i % 53, entry, 0x70000+i, 0x71000+i)
            record[33] = flags
            cpu.mem_write(SUMMARY, bytes(record))
            cpu.mem_write(0xc94f, struct.pack('<I', SUMMARY if flags & 1 else 0x1234))
            cpu.mem_write(0x1f10, b'\x42')
            cpu.mem_write(0x193a, struct.pack('<I', i % 5 != 0))
            cpu.mem_write(0x194b, bytes([2 if i % 11 < 3 else 0]))
            cpu.mem_write(0x194d, struct.pack('<II', mx & 0xffffffff, my))
            calls.clear()
            run(cpu, entry, mode, 0, SUMMARY)
            digest.update(cpu.mem_read(SUMMARY, 88))
            digest.update(cpu.mem_read(0xc94f, 4))
            digest.update(cpu.mem_read(0x1f10, 1))
            digest.update(calls)
        hashes[f'{entry:X}'] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, count=300, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2) + '\n')
