"""Verify both Watcom digit alphabets and their indexed loads in LE:1."""
import argparse
import hashlib
from pathlib import Path
import string

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def check(code):
    digits = (string.digits + string.ascii_lowercase).encode('ascii') + b'\0'
    for start, load, opcode in [(0x14ab, 0x14f4, b'\x2e\x8a\x82'),
                                (0x1547, 0x1593, b'\x2e\x8a\x92')]:
        if code[start-1:start+len(digits)+1] != b'\xc3' + digits + b'\x51':
            raise ValueError(f'Unexpected table or boundary at {start:X}')
        if code[load:load+7] != opcode + start.to_bytes(4, 'little'):
            raise ValueError(f'Unexpected CS:[EDX+disp32] load at {load:X}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    exe = (parser.parse_args().game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown original executable')
    check(read_le_objects(exe, INNER_MZ)[1][0]['payload'])
    print('PASS: both 37-byte alphabets, boundaries and indexed reads')
