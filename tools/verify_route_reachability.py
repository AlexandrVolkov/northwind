#!/usr/bin/env python3
"""Check control-flow reachability of the original contour search."""
import argparse
from collections import deque
import hashlib
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_IMM
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects


def analyze(code):
    decoder = Cs(CS_ARCH_X86, CS_MODE_32)
    decoder.detail = True
    pending = deque([0x73f5])
    reached = set()
    branches = []
    indirect = []
    while pending:
        address = pending.popleft()
        if address in reached or not 0x73f5 <= address < 0x79c0:
            continue
        instruction = next(decoder.disasm(code[address:address + 15], address, count=1), None)
        if instruction is None:
            raise ValueError(f'Cannot decode LE:1 {address:05X}')
        reached.add(address)
        next_address = address + instruction.size
        mnemonic = instruction.mnemonic
        if mnemonic.startswith('j'):
            if instruction.operands[0].type == X86_OP_IMM:
                target = instruction.operands[0].imm
                branches.append((address, target))
                pending.append(target)
            else:
                indirect.append(address)
            if mnemonic != 'jmp':
                pending.append(next_address)
        elif not mnemonic.startswith('ret'):
            pending.append(next_address)
    return reached, branches, indirect


def verify(game):
    executable = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(executable).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown NORWIND.EXE version')
    code = read_le_objects(executable, INNER_MZ)[1][0]['payload']
    reached, branches, indirect = analyze(code)
    dead = [address for address in reached if 0x7976 <= address < 0x79b6]
    if indirect or dead:
        raise ValueError(f'Unexpected indirect jumps {indirect} or reachable tail {dead}')
    for target, expected in {0x7888: {0x78b1, 0x7971},
                             0x78df: {0x78db}, 0x7976: set(),
                             0x79b6: {0x784e}}.items():
        actual = {source for source, destination in branches if destination == target}
        if actual != expected:
            raise ValueError(f'Incoming edges to {target:05X}: {actual} != {expected}')
    return len(reached)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    count = verify(parser.parse_args().game)
    print(f'PASS: {count} reachable instructions; 7976..79B5 unreachable')
