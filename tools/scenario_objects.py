"""C101. Execute 2DF8 and 36F0 with SCN/COLOR/OBE/TRE files, not call stubs."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX,
    UC_X86_REG_ECX as CX, UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI,
    UC_X86_REG_EDI as DI, UC_X86_REG_EBP as BP, UC_X86_REG_ESP as SP,
    UC_X86_REG_EFLAGS as FLAGS, UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP
from scenario_services import install_services

HEADER, POOL, TREES = 0x30000, 0x400000, 0x200000
RANGES = [(0, 0x4000), (HEADER, 0x1200), (POOL, 0xc0000), (TREES, 0x60000)]


def pattern(length, seed):
    return bytes((i*73 + seed*17 + (i >> 8)) & 255 for i in range(length))


def cases():
    result = [dict(kind='real', map=m, armies=6, missing='', fail_alloc=False)
              for m in [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22]]
    for i in range(18):
        result.append(dict(kind='synthetic', map=(1, 9, 10, 21, 99)[i % 5],
            players=(1, 2, 8, 9)[i % 4], armies=1+i % 6,
            color_size=(0, 127, 256, 300)[i % 4],
            object_size=(0, 1, 63, 65535, 65536, 65537)[i % 6],
            missing='', fail_alloc=False))
    for missing in ['scena_21.scn', 'color_00.tab', 'color_01.tab', 'p00.obe', 'p07.obe', 'army__00.tre']:
        result.append(dict(kind='synthetic', map=21, players=8, armies=6,
            color_size=256, object_size=63, missing=missing, fail_alloc=False))
    result.append(dict(kind='synthetic', map=21, players=8, armies=6,
        color_size=256, object_size=63, missing='', fail_alloc=True))
    return result


def files(case, game):
    if case['kind'] == 'real':
        return {p.name.lower(): p.read_bytes() for p in game.iterdir()
                if p.suffix.upper() in ('.SCN', '.TAB', '.OBE', '.TRE')}
    n = case['players']
    scn = bytearray(pattern(20+n*114, case['map']))
    scn[:2] = bytes([n, 5])
    for i in range(n):
        at = 20+114*i
        scn[at] = i
        scn[at+1] = i % 3
        scn[at+2:at+15] = f'p{i:02}.obe'.encode().ljust(13, b'\0')
    result = {f'scena_{case["map"]:02}.scn': bytes(scn)}
    for i in range(n):
        result[f'color_{i:02}.tab'] = pattern(case['color_size'], i+30)
        result[f'p{i:02}.obe'] = pattern(case['object_size'], i+60)
    for i in range(case['armies']):
        result[f'army__{i:02}.tre'] = pattern(18+i*97, i+90)
    result.pop(case['missing'], None)
    return result


def globals_for(case):
    ds = bytearray((i*37+11) & 255 for i in range(0x4000))
    def put(at, value): struct.pack_into('<I', ds, at, value)
    ds[0x190:0x19e] = b'scena_01.scn\0\0'
    ds[0x1f0:0x1fe] = b'army__00.tre\0\0'
    ds[0x210:0x21e] = b'color_00.tab\0\0'
    put(0x696, HEADER)
    ds[0x1ec5] = case['map']
    ds[0x6c7] = case['armies']
    for a in range(case['armies']):
        at = 0x6ca+a*86
        ds[at+8] = a
        for j in range(1, 17): put(at+0x11+j*4, TREES+a*0x10000+(j-1)*0x800)
    return ds


def generate(game):
    cpu = machine(game)
    cpu.mem_map(0x160000, 0x4a0000)
    reg, setreg, write = cpu.reg_read, cpu.reg_write, cpu.mem_write
    state = {}
    used = {}

    install_services(cpu, state, used)
    rows = []
    for case in cases():
        for start, length in RANGES: write(start, b'\xa5'*length)
        write(0, bytes(globals_for(case)))
        state.update(case=case, files=files(case, game), calls=[], open={}, next=5)
        write(0x80000, struct.pack('<I', STOP))
        for r in (AX, BX, CX, DX, SI, DI, BP): setreg(r, 0)
        setreg(SP, 0x80000); setreg(FLAGS, 2)
        cpu.emu_start(BASE+0x2df8, STOP, count=100000)
        if reg(IP) != STOP or reg(SP) != 0x80004:
            raise ValueError(('bad return', case, hex(reg(IP))))
        if state['open']: raise ValueError(('unclosed files', case))
        rows.append(dict(case=case, error=reg(AX), carry=bool(reg(FLAGS) & 1),
            hashes=[hashlib.sha256(cpu.mem_read(a, n)).hexdigest() for a, n in RANGES],
            calls=state['calls']))
    return dict(rows=rows, sources=dict(sorted(used.items())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':'))+'\n')
