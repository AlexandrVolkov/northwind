"""C72. Scan LE:1 and every WRK for direct CFAC and FS:B9 transfers and execute their argument setup."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EAX as AX, UC_X86_REG_ECX as CX, UC_X86_REG_EIP as IP
from analyze_executable import analyze
from forestry_source import source_constants
from verify_campaign_marks import machine
from verify_forestry import ForestryOracle, synthetic_catalog


def calls(code, direct):
    for i, op in enumerate(code):
        if direct and op in (0xe8, 0xe9) and i+5 <= len(code):
            if i+5+struct.unpack_from('<i', code, i+1)[0] == 0xcfac:
                yield i
        if op in (0x64, 0x67) and code[i:i+7].startswith((
                bytes.fromhex('6467ff16b900'), bytes.fromhex('6467ff26b900'),
                bytes.fromhex('6764ff16b900'), bytes.fromhex('6764ff26b900'),
                bytes.fromhex('64ff15b9000000'), bytes.fromhex('64ff25b9000000'))):
            yield i


def generate(game):
    report, code = analyze(game)
    if not any(s['fs_slot'] == 0xb9 and s['target_offset'] == 0xcfac for s in report['fs_assignments']):
        raise ValueError('Unexpected FS:B9 assignment')
    start = {0x85c7: 0x85bd, 0x11bd3: 0x11bca, 0x8cb: 0x8c2, 0xf7e: 0xf74}
    sites = {}
    modules = {'LE:1':code, **{p.name:p.read_bytes() for p in sorted(game.glob('ARMY__*.WRK'))}}
    for name, data in modules.items():
        cpu = machine(game)
        cpu.mem_write(0x20000, data)
        for addr in calls(data, name == 'LE:1'):
            cpu.reg_write(AX, 0xeeee)
            cpu.reg_write(CX, 0x4444)
            cpu.emu_start(0x20000+start[addr], 0x20000+addr, count=10)
            if cpu.reg_read(IP) != 0x20000+addr or cpu.reg_read(CX) != 0x101:
                raise ValueError((name, addr))
            sites[f'{name}+{addr:X}'] = cpu.reg_read(AX)&65535
    if len(sites) != 4 or len(modules) != 7:
        raise ValueError((sites, modules.keys()))
    oracle = ForestryOracle(code, report['fs_assignments'], source_constants(game))
    hashes = {}
    for ax in sorted(set(sites.values())):
        digest = hashlib.sha256()
        for seed in range(8):
            for y in range(8):
                for x in range(8):
                    tiles = [0xabc00000 | ((i*7+seed)%16) for i in range(64)]
                    # Include uniform cells of a different subtype, so AX=0 changes the map.
                    tiles[8*y+x] = [19, 20, 21, 16, 17, 0, 5, 15][seed]
                    oracle.terrain(8, 8, tiles, synthetic_catalog(3), seed*35)
                    digest.update(oracle.clear(x, y, ax))
        hashes[str(ax)] = digest.hexdigest()
    return {'sites':sites, 'hashes':hashes}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
