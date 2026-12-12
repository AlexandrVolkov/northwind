"""C5: test the two suspected WORK 358 consumers against the local executable."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP)
from analyze_executable import INNER_MZ, read_le_objects
from interface_source import spr_records
from verify_campaign_marks import BASE, machine

ROOT = Path(__file__).resolve().parents[1]
BUFFER = 0x50000


def check(game):
    raw = (game / 'WORK.SPR').read_bytes()
    manifest = json.loads((ROOT / 'assets/imported/work_large/manifest.json').read_text())
    if hashlib.sha256(raw).hexdigest() != manifest['source_sha256']:
        raise ValueError('Unexpected WORK.SPR')
    data = spr_records(raw)[358]
    print('Record bytes, trailing zeroes:', len(data), len(data)-len(data.rstrip(b'\0')))
    cpu = machine(game)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    ds = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']

    # Full byte domain. MOVZX at EB45 clears the high byte before loading AL.
    for relation in range(256):
        cpu.reg_write(UC_X86_REG_EAX, relation)
        cpu.reg_write(UC_X86_REG_EDI, BUFFER)
        cpu.emu_start(BASE+0xeb59, BASE+0xeb63, count=5)
        image = struct.unpack('<H', cpu.mem_read(BUFFER+21, 2))[0]
        if image != 358+max(1, relation):
            raise ValueError(f'Diplomacy image {image} at relation {relation}')

    calls = []

    def draw(cpu, address, size, data):
        calls.append((address-BASE, *(cpu.reg_read(r) for r in
                      (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI))))

    for address in (0x1d7af, 0x3eea, 0x1e133):
        cpu.mem_write(BASE+address, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, draw, begin=BASE+address, end=BASE+address)

    length = struct.unpack_from('<I', ds, 0x3e8f)[0]
    sliders = []
    for pos in range(0x3e98, 0x3e98+length, 30):
        if ds[pos] != 0x8c:
            continue
        sliders.append(pos)
        record = bytearray(ds[pos:pos+30])
        x, y = struct.unpack_from('<II', record, 4)
        width, color = record[18], record[22]
        for i in range(300):
            maximum = 1+i%255
            current = (i*13) % (maximum+1)
            record[20:22] = bytes([current, maximum])
            cpu.mem_write(BUFFER, bytes(record))
            cpu.reg_write(UC_X86_REG_EDI, BUFFER)
            calls.clear()
            cpu.emu_start(BASE+0xe0b2, BASE+0xe4f4, count=128)
            split = x+width*current//maximum
            expected = [(0x1d7af, x, y, split, y, color),
                        (0x1d7af, split, y, x+width, y, 0),
                        (0x3eea, x, y, width, 1, BUFFER)]
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0xe4f4 or calls != expected:
                raise ValueError(f'Unexpected slider path {pos:X}, case {i}: {calls}')
    if sliders != [0x3f2e, 0x3f4c, 0x3fc4, 0x3fe2, 0x405a, 0x4078, 0x412c, 0x414a]:
        raise ValueError(sliders)
    print('256 ADC results and 2400 slider traces matched. Neither path selects 358.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    check(parser.parse_args().game)
