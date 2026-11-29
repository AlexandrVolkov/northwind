#!/usr/bin/env python3
"""Inspect the 256-entry pixel expansion dispatch table in LE:3."""
import argparse
import hashlib
from pathlib import Path
import struct

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def inspect(game):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    objects = read_le_objects(executable, INNER_MZ)[1]
    code, data = objects[0]['payload'], objects[2]['payload']
    offsets = [struct.unpack_from('<I', data, 0x9b69 + 4 * index)[0] for index in range(256)]
    if len(set(offsets)) != 256 or offsets != sorted(offsets) or offsets[0] != 0x16a8e or offsets[-1] != 0x176b2:
        raise ValueError('Unexpected pixel dispatch table')
    for first, last in zip(offsets, offsets[1:] + [0x176be]):
        if code[last - 1] != 0xc3:
            raise ValueError(f'Entry {first:05X} does not end in RET')
    in_block = [offset for offset in offsets if 0x16e12 <= offset < 0x17e12]
    return len(offsets), len(in_block), offsets[0], offsets[-1]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    total, block, first, last = inspect(parser.parse_args().game)
    print(f'PASS: {total} entries {first:05X}..{last:05X}; {block} begin in C16 block')
