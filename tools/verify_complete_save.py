"""C53: FEC6 through both container closes, including FAB4 and 10CA0."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_EFLAGS, UC_X86_REG_EIP
from analyze_executable import analyze
from forestry_source import source_constants
import verify_campaign_transfer as vt
import verify_state_writer as sw
from verify_campaign_regions import REGION, STATE, fill
from verify_campaign_slot import WRITE

REGIONS = 0x4f4000
ROUTES, EXTRA, STATES, TABLES = 0x4c0000, 0x4d2000, 0x4da000, 0x4ea000


class CompleteOracle(vt.SendOracle):
    RANGES = {'complete': ([(0xfec6, 0xff3a), (0xf8e1, 0xfc63), (0x10ca0, 0x10e19)], [])}


def initial(case):
    i = case['index']
    if i%3 == 0:
        return {}
    records = [(0x22, ['01020304'])]
    if i%3 == 2:
        reserve = i >= 12
        records = [(case['place'] << 16 | 0x11, [0xe0000 if reserve else 256]),
                   (0x99, [0x6800 if reserve else 512])] + records
    return {'save': bytearray(vt.container(records))}


def setup(cpu, case):
    w = cpu.mem_write
    i, seed, count, n = (case[k] for k in ('index', 'seed', 'count', 'players'))
    w(0, bytes(vt.DS_CLEAR))
    w(0x400000, bytes(0x100000))
    w(0x9000, bytes(0x100))
    # Reuse the state writer's header and map generator, then install disjoint
    # ranges for the larger pools, statistics and region table.
    sw.fill(w, dict(case, segments=1, players=1), vt.Lcg(seed))
    w(0x6c6, bytes([n, case['armies'], n, count]))
    w(0x1972, bytes([i%n]))
    w(0x1cad, fill(seed+3, 536))
    w(0x1cc5, bytes([3, (count+2)//3, case['place']&255, case['place']>>8]))
    w(0x3e87, struct.pack('<I', REGIONS))
    w(REGIONS, fill(seed, REGION*count))
    for addr, start, length in [(0x6aa, sw.POOL, n*65536), (0x6b6, ROUTES, n*8192),
                                (0x6b2, EXTRA, 32768), (0x6ba, STATES, n*STATE)]:
        w(addr, struct.pack('<I', start))
        pattern = bytes((x*13+seed+addr)&255 for x in range(256))
        w(start, (pattern*(length//256+1))[:length])
    for j in range(case['armies']):
        start = TABLES+0x2000*j
        length = (seed+j*117)%1024
        w(0x6ca+86*j, struct.pack('<I', start+length))
        w(0x6ca+86*j+81, struct.pack('<I', start))
        w(start, fill(seed+j, length))
    w(sw.POOL+0x804, struct.pack('<II', *case['obj']))


def generate(game, dump):
    report, code = analyze(game)
    o = CompleteOracle(code, report['fs_assignments'], source_constants(game))
    cpu = o.cpu
    state, log, cases = {}, [], []
    cpu.hook_add(UC_HOOK_INTR, vt.make_dos(o, state, log))

    def find():
        cpu.reg_write(UC_X86_REG_EDI, sw.POOL+0x800)
        cpu.reg_write(UC_X86_REG_EFLAGS, (cpu.reg_read(UC_X86_REG_EFLAGS) & ~64) | (0 if case['found'] else 64))
        o.ret()

    o.stubs = {0x1eca0: find}
    for i in range(24):
        count = [1, 9, 12][i//4%3]
        pos = (7*i+3)%count
        case = dict(index=i, seed=0xfec6+i, count=count, place=pos%3+(pos//3)*256,
                    w=8+i%7, h=8+(i*2)%7, armies=1+i%5, players=[1,2,8,9][i%4],
                    found=i//3%2, obj=[32+i*23, 3145-i*37])
        o.prepare(32, 32)
        o.mode = 'complete'
        log.clear()
        state.update(files=initial(case), open={}, pos={}, cf=False)
        setup(cpu, case)
        o.run(o.CODE+WRITE)
        if cpu.reg_read(UC_X86_REG_EIP) != o.STOP or state['open']:
            raise ValueError(f'Case {i} failed to close')
        data = bytes(state['files']['save'])
        if dump:
            dump.mkdir(parents=True, exist_ok=True)
            (dump/f'{i}.sav').write_bytes(data)
        size = int.from_bytes(data[:4], 'little')
        pos = 4
        keys, lengths = [], []
        while pos+8 <= len(data) and len(keys) < size:
            length, key = struct.unpack_from('<II', data, pos)
            keys.append(key)
            lengths.append(length)
            if key == 0x22 and data[pos+8:pos+8+length] != bytes.fromhex('01020304'):
                raise ValueError(f'Case {i}: changed unrelated data')
            pos += length+8
        # Growing 11h overwrites later records. F9DA then increments the old count.
        short = i%3 == 2 and i < 12
        expected = [case['place'] << 16 | 0x11, 0x99]
        if i%3 == 1:
            expected.insert(0, 0x22)
        elif i%3 == 2 and not short:
            expected.append(0x22)
            if lengths != [0xe0000, 0x6800, 4]:
                raise ValueError((i, lengths))
        if pos != len(data) or keys != expected or size != (4 if short else len(keys)):
            raise ValueError((i, len(data), pos, size, keys))
        case.update(declared=size, readable=len(keys), size=len(data), sha256=hashlib.sha256(data).hexdigest())
        cases.append(case)
    return dict(source_sha256=report['source_sha256']['NORWIND.EXE'], cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--dump', type=Path)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game, args.dump), indent=2)+'\n')
