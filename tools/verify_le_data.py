"""C59. Validate the nine non-executable spans of the pinned LE:1."""
import argparse
import hashlib
from pathlib import Path
from string import digits, ascii_lowercase

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
from verify_entry_padding import verify as verify_padding
from verify_c27_digits import check as verify_digits

ALPHABET = (digits+ascii_lowercase).encode('ascii')+b'\0'
SPANS = {
    3: b'\x90'*13, 0x1cb: b'\0',
    0x1ce: (b'WATCOM C/C++32 Run-Time system. (c) Copyright by WATCOM International Corp. '
            b'1988-1994. All rights reserved.'+bytes.fromhex('8d4000030000000000')+b'con\0'),
    0x5a9: b'\0', 0x658: b'WVIDEO', 0x14ab: ALPHABET, 0x1547: ALPHABET,
    0x2473: bytes(13), 0x11bdf: b'\0',
}


def check(code):
    verify_padding(code)
    verify_digits(code)
    for start, data in SPANS.items():
        if code[start:start+len(data)] != data:
            raise ValueError(f'Unexpected runtime data at {start:X}')
    for entry, resume in ((0x1cc, 0x246), (0x656, 0x65e)):
        if code[entry] != 0xeb or entry+2+int.from_bytes(code[entry+1:entry+2], 'little', signed=True) != resume:
            raise ValueError(f'Unexpected jump at {entry:X}')
    if code[0x461:0x46c] != bytes.fromhex('ba4202000066b8013dcd21'):
        raise ValueError('Expected DOS open of con')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    exe = (parser.parse_args().game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown executable')
    check(read_le_objects(exe, INNER_MZ)[1][0]['payload'])
