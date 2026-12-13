"""C47: run widget iteration over the actual (non-randomized) LE:3 records."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, EXE_SHA256, STOP, machine


def generate(game):
    cpu = machine(game)
    raw = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    hashes = {}

    def record(uc, target, *_):
        digest.update(struct.pack('<IIB', target, uc.reg_read(UC_X86_REG_EDI), uc.reg_read(UC_X86_REG_EAX)&255))

    targets = set()
    for start, rows in [(0xb1c4, 19), (0xb3c9, 11)]:
        for j in range(rows):
            targets.add(struct.unpack_from('<I', raw, start+j*27+17)[0])
    for target in targets:
        cpu.mem_write(target, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, record, begin=target, end=target)
    for entry in (0x1b588, 0x1b5ad, 0x1b5d8):
        digest = hashlib.sha256()
        for flag in range(256):
            cpu.mem_write(0xb1c4, raw[0xb1c4:0xb50e])
            cpu.mem_write(0xb50f, bytes([flag]))
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.emu_start(BASE+entry, STOP, count=1000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP:
                raise ValueError(hex(entry))
            for start, size in [(0xb1c4, 19*27+4), (0xb3c9, 11*27+4)]:
                digest.update(cpu.mem_read(start, size))
        hashes[f'{entry:X}'] = digest.hexdigest()
    digest = hashlib.sha256()
    for address in (0xdc69, 0xdc81):
        digest.update(struct.pack('<I', address))
        digest.update(raw[address:raw.index(b'\xff', address)].decode('cp866').encode('utf-8'))
    return dict(source_sha256=EXE_SHA256, hashes=hashes, messages_sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
