"""C10: run FEC6 -> FAB4 -> 10CA0, skip record 11h, then write 99h to an emulated DOS file."""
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
from verify_campaign_regions import fill, REGION, STATE, PARTICIPANT
from verify_campaign_slot import REGIONS, WRITE


class SnapshotOracle(vt.SendOracle):
    RANGES = {'snapshot': ([(0xfec6, 0xff3a), (0xf8e1, 0xfaba), (0x10ca0, 0x10e19)], [])}


def generate(game):
    report, code = analyze(game)
    o = SnapshotOracle(code, report['fs_assignments'], source_constants(game))
    cpu = o.cpu
    state, log, cases = {}, [], []
    cpu.hook_add(UC_HOOK_INTR, vt.make_dos(o, state, log))
    cpu.mem_write(o.CODE+0xfab9, b'\xc3')

    def find():
        cpu.reg_write(UC_X86_REG_EDI, o.POOL+0x800)
        cpu.reg_write(UC_X86_REG_EFLAGS, (cpu.reg_read(UC_X86_REG_EFLAGS) & ~0x40) | (0 if found else 0x40))
        o.ret()

    o.stubs = {0x1eca0: find}
    for i in range(36):
        count = (1, 9, 12)[i%3]
        armies = (2, 8, 9, 16)[i//3%4]
        pos = (i*7+3)%count
        found = i%2
        seed = 0x10ca0+i
        player = (i*5)%armies
        obj = [32+i*23, 3145-i*37]
        o.prepare(32, 32)
        o.mode = 'snapshot'
        log.clear()
        state.update(files={}, open={}, pos={}, cf=False)
        w = cpu.mem_write
        w(0, bytes(vt.DS_CLEAR))
        w(0x2b8, vt.SAVE_NAME)
        w(0x1972, bytes([player]))
        w(0x1cad, fill(seed+3, 24+512))
        w(0x1cc5, bytes([3, (count+2)//3, pos%3, pos//3]))
        w(0x6c9, bytes([count]))
        w(0x6c6, bytes([armies]))
        w(0x3e87, struct.pack('<I', REGIONS))
        w(REGIONS, fill(seed, REGION*count))
        w(0x6ba, struct.pack('<I', REGIONS+0x20000))
        w(REGIONS+0x20000, fill(seed+1, STATE*armies))
        w(0x97a, fill(seed+2, PARTICIPANT*armies))
        w(o.POOL+0x804, struct.pack('<II', *obj))
        w(0x6aa, struct.pack('<I', o.POOL))
        o.run(o.CODE+WRITE)
        if cpu.reg_read(UC_X86_REG_EIP) != o.STOP:
            raise ValueError(f'case {i} did not return')
        data = bytes(state['files']['save'])
        regions = bytes(cpu.mem_read(REGIONS, count*REGION))
        expected = (struct.pack('<III', 1, 537+count*REGION, 0x99) + bytes([player])
                    + bytes(cpu.mem_read(0x1cad, 536)) + regions)
        if data != expected:
            raise ValueError(f'case {i} size {len(data)} vs {len(expected)}, header {data[:12].hex()}')
        cases.append(dict(seed=seed, count=count, armies=armies, pos=pos, player=player, found=found,
                          obj=obj, sha256=hashlib.sha256(data).hexdigest()))
    return dict(source_sha256=report['source_sha256']['NORWIND.EXE'], cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
