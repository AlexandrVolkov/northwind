#!/usr/bin/env python3
"""Check the branch around Watcom runtime data in LE:1."""
import argparse
import hashlib
from pathlib import Path

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def verify(game):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    code = read_le_objects(executable, INNER_MZ)[1][0]['payload']
    if code[0x1cc] != 0xeb:
        raise ValueError('Missing short jump before runtime banner')
    target = 0x1ce + int.from_bytes(code[0x1cd:0x1ce], signed=True)
    if target != 0x246:
        raise ValueError(f'Runtime banner jump targets {target:X}, expected 246')
    banner = code[0x1ce:0x239].decode('ascii')
    if not banner.startswith('WATCOM C/C++32 Run-Time system.') or not banner.endswith('All rights reserved.'):
        raise ValueError('Unexpected Watcom runtime banner')
    if code[0x242:0x246] != b'con\0' or code[0x246] != 0xfb:
        raise ValueError('Unexpected service data or executable reentry')
    return len(banner), hashlib.sha256(code[0x1ce:0x246]).hexdigest()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    arguments = parser.parse_args()
    length, digest = verify(arguments.game)
    print(f'PASS: {length}-byte runtime banner; skipped region SHA-256 {digest}')
