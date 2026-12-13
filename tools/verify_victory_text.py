#!/usr/bin/env python3
"""Verify the statistics texts of the victory screen (LE:1 0x1CCCD..0x1CE99) with Unicorn: the real code with its callees 1D0F4 (end of a string), 1D108 (append a string),
1D11E (append a number) and 13B49/13BD8 (signed decimal, digit table DS:6A76), no stubs, over the LE:3 data of NORWIND.EXE. ESI = [B1C0] + 22h, the totals of the summary record
(OriginalCampaignTotals, C39). Each of the ten buffers E25E, E36A, E46A, E576, E676, E783, E88D, EB8D, EA8D, E98D gets a label, a number and the string at EC8D (FFh), then FFh at
its end. A [B1C0] of 0 writes nothing."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
from analyze_executable import analyze, read_le_objects, INNER_MZ
from verify_combat import CombatOracle
from forestry_source import source_constants

ENTRY = 0x1cccd; MARK = 0xf800
BUFFERS = [0xe25e, 0xe36a, 0xe46a, 0xe576, 0xe676, 0xe783, 0xe88d, 0xeb8d, 0xea8d, 0xe98d]


class VictoryOracle(CombatOracle):
    RANGES = {'victory': ([(0x1cccd, 0x1ce9a), (0x1d0f4, 0x1d13e), (0x13b49, 0x13c56)], [])}


def value(rng):
    return rng.choice([0, 1, 9, 10, 99, 100, 12345, 0x7fffffff, 0x80000000, 0xffffffff, rng.randrange(1 << 32), rng.randrange(1000), rng.randrange(1 << 16)])


def generate(game):
    constants = source_constants(game); report, code = analyze(game)
    exe = (game / 'NORWIND.EXE').read_bytes(); _, objs = read_le_objects(exe, INNER_MZ); le3 = objs[2]['payload']
    o = VictoryOracle(code, report['fs_assignments'], constants)
    rng = random.Random(0x1cccd); done = []; digest = hashlib.sha256()
    for n in range(300):
        totals = bytearray(rng.randrange(256) for _ in range(0x22))
        for at in (0, 4, 8, 0x0c, 0x10, 0x16, 0x1a, 0x1e): totals[at:at + 4] = struct.pack('<I', value(rng))
        empty = n % 50 == 7
        o.prepare(32, 32); o.mode = 'victory'
        o.cpu.mem_write(0, bytes(0x10000)); o.cpu.mem_write(0, le3)
        o.cpu.mem_write(MARK + 0x22, bytes(totals)); o.cpu.mem_write(0xb1c0, struct.pack('<I', 0 if empty else MARK))
        o.run(o.CODE + ENTRY)
        out = b''.join(bytes(o.cpu.mem_read(b, 0x100)) for b in BUFFERS)
        digest.update(out); done.append({'totals': totals.hex(), 'empty': empty, 'sha256_prefix': hashlib.sha256(out).hexdigest()[:10]})
    return {'format_version': 1, 'source_sha256': {k: report['source_sha256'][k] for k in ['NORWIND.EXE']}, 'buffers': BUFFERS,
            'le3_initial': {hex(b): le3[b:b + 0x100].hex() for b in BUFFERS}, 'cases': done,
            'results': {'victory': {'case_count': len(done), 'sha256': digest.hexdigest()}}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game)) + '\n', encoding='utf-8')
