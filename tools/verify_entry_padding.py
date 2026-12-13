"""Validate the five small non-code spans beside C42 entries in the pinned LE:1."""
import argparse
import hashlib
from pathlib import Path

from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import EXE_SHA256

# Offset, length, filler, expected following instruction prefix.
PADDING = [(3, 13, 0x90, 0x68), (0x1cb, 1, 0, 0xeb), (0x5a9, 1, 0, 0x56),
           (0x2473, 13, 0, 0xfc), (0x11bdf, 1, 0, 0x50)]


def verify(code):
    for start, size, fill, next_byte in PADDING:
        before = b'\xeb\xfd' if start == 3 else b'\xc3'
        if (code[start-len(before):start] != before or code[start:start+size] != bytes([fill])*size
                or code[start+size] != next_byte):
            raise ValueError(f'Unexpected layout at {start:X}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    raw = (parser.parse_args().game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected NORWIND.EXE')
    verify(read_le_objects(raw, INNER_MZ)[1][0]['payload'])
