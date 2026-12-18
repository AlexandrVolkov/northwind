"""C77. Trace the diplomacy widget copies and exhaust the random selector byte."""
import argparse
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESP

from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine, run
from verify_diplomacy_windows import TEMPLATES, extract

ROOT = Path(__file__).resolve().parents[1]
LOADS = (0xeb39, 0xeafe, 0xeb89, 0xe788, 0xe8ba, 0xe96d, 0xea5b)


def check(game):
    exe = (game/'NORWIND.EXE').read_bytes()
    data = read_le_objects(exe, INNER_MZ)[1][2]['payload']
    catalog = json.loads((ROOT/'data/diplomacy_windows.json').read_bytes())
    if extract(data) != catalog:
        raise ValueError('Diplomacy export differs from NORWIND.EXE')
    cpu = machine(game)
    cpu.mem_write(0, data)
    for load, template in zip(LOADS, TEMPLATES, strict=True):
        if cpu.mem_read(BASE + load, 5) != struct.pack('<BI', 0xbe, template):
            raise ValueError(f'Unexpected MOV ESI at {load:X}')
        cpu.mem_write(0xdce, struct.pack('<I', 0x7f2))
        cpu.mem_write(0x7f1, b'\xa5' * 32)
        run(cpu, 0xdf7e, 1, 0, template)
        expected = b'\xa5' + data[template:template+30] + b'\xa5'
        if cpu.mem_read(0x7f1, 32) != expected or cpu.mem_read(0xdce, 4) != struct.pack('<I', 0x810):
            raise ValueError(f'Unexpected copy from {template:X}')
    # Only the RNG service is replaced. E798 computes the type offset and
    # E7BB..E7CA select the original FF-terminated string and store its address.
    cpu.mem_write(BASE + 0x9e69, b'\xa0' + struct.pack('<I', 0x90000) + b'\xc3')
    cpu.reg_write(UC_X86_REG_EDI, 0x90001)
    cpu.reg_write(UC_X86_REG_EDX, 0x7f2)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    checked = 0
    for kind, row in enumerate(catalog['types']):
        variants = row['variants']
        if not variants:
            continue
        callback = 0xed01 if row['replies'][0] == row['replies'][1] else 0xecd8
        for sample in range(256):
            cpu.mem_write(0x90000, bytes([sample, kind]))
            cpu.mem_write(0x7fe, struct.pack('<I', 0xecd8) + bytes(6))
            cpu.emu_start(BASE+0xe798, BASE+0xe7cd, count=5000)
            selected = variants[sample * len(variants) >> 8]['offset']
            pair = struct.unpack('<I2xI', cpu.mem_read(0x7fe, 10))
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0xe7cd or pair != (callback, selected):
                raise ValueError(f'Selector mismatch for type {kind}, sample {sample}')
            checked += 1
    print(f'{len(TEMPLATES)} templates, {checked} selections')
    return checked


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    check(parser.parse_args().game)
