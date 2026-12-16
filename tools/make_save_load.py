"""C101. FAB4 -> relocate and clear destinations -> FC63. Full block hashes."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import UC_X86_REG_EFLAGS, UC_X86_REG_EIP
from analyze_executable import analyze
from forestry_source import source_constants
import verify_campaign_transfer as vt
import verify_state_writer as sw
from verify_state_reader import ReaderOracle, WRITE, READ


def generate(game):
    report, code = analyze(game)
    o = ReaderOracle(code, report['fs_assignments'], source_constants(game))
    state = {}
    cpu = o.cpu
    cpu.hook_add(UC_HOOK_INTR, vt.make_dos(o, state, []))

    def load_map():
        o.ret()
        cpu.reg_write(UC_X86_REG_EFLAGS, cpu.reg_read(UC_X86_REG_EFLAGS) & ~1)

    o.stubs = {0x10ca0: o.ret, 0x15501: o.ret, 0x2d9e: load_map}
    rows = []
    for i in range(24):
        case = dict(w=1+i%12, h=1+i%12, segments=1+i%2, players=1+i%8,
                    armies=1+i%2, place=0x101)
        o.prepare(32, 32)
        o.mode = 'state'
        state.update(files={}, open={}, pos={})
        cpu.mem_write(0, bytes(vt.DS_CLEAR))
        cpu.mem_write(0x400000, bytes(0x100000))
        sw.fill(cpu.mem_write, case, vt.Lcg(101+i))
        cpu.mem_write(0x1972, bytes([case['players']-1]))

        def run(entry):
            o.run(o.CODE + entry)
            if cpu.reg_read(UC_X86_REG_EIP) != o.STOP or cpu.reg_read(UC_X86_REG_EFLAGS) & 1:
                raise ValueError((i, hex(entry)))

        run(WRITE)
        n = case['w']**2
        blocks = [(sw.HEADER, 0xf50), (sw.FOG, n), (sw.TABLE, n*4), (sw.PLANES, n*12),
                  (sw.POOL, case['segments']*65536), (sw.ROUTES, case['segments']*8192),
                  (sw.EXTRA, 32768), (sw.PARTICIPANTS, case['players']*0x1a35)]
        pointers = [0x696, 0x18da, 0x18ee, 0x18ce, 0x6aa, 0x6b6, 0x6b2, 0x6ba]
        for k in range(case['armies']):
            p = 0x6ca + k*0x56
            start = sw.ARMIES + k*0x2000
            blocks.append((start, int.from_bytes(cpu.mem_read(p, 4), 'little') - start))
            pointers.extend([p, p+0x51])

        def hashes(delta):
            return [hashlib.sha256(cpu.mem_read(a+delta+(0x4d if not delta and a == sw.HEADER else 0), size)).hexdigest() for a, size in blocks]

        before = hashes(0)
        cpu.mem_write(0x400000, b'\xa5'*0x100000)
        for p in pointers:
            value = int.from_bytes(cpu.mem_read(p, 4), 'little')
            cpu.mem_write(p, struct.pack('<I', value + 0x50000))
        run(READ)
        if hashes(0x50000) != before:
            raise ValueError((i, [j for j, h in enumerate(hashes(0x50000)) if h != before[j]]))
        rows.append(before)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':')) + '\n')
