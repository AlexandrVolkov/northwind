#!/usr/bin/env python3
"""AH = 0 of the object scripts of ARMY__0n.WRK: how many bytes of 9E41 (FS:109) each spends.

The arrival from another map (10802..) runs AH = 0 of the new object and then copies the carried record over it,
so only the random bytes stay (docs/object-scripts.md). For every script entry of the templates
(assets/imported/templates.json, ``wrk_entry_offset``) the tool follows the AH = 0 branch of the dispatch
(``test ah,ah`` with ``je`` to the branch or ``jne`` past it; ``cmp ah,1`` with ``jne`` to another entry,
whose AH = 0 is then read) through unconditional jumps up to ``ret`` and records the FS services it calls.

A branch that calls only FS:4D (AE3A: it writes the record) and FS:109 spends one byte per FS:109; a branch
with any other service or with a conditional jump is listed under ``other`` (the camp, the switch, fences and
bridges with FS:1D and FS:55): the port treats those by hand or counts them as debt.

    python tools/wrk_init_random.py --game "$NORTHWIND_GAME" [--write data/original_wrk_init.json]
"""
import argparse
import json
from pathlib import Path

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

ROOT = Path(__file__).resolve().parents[1]
RECORD_ONLY = {'dword ptr fs:[0x4d]'}
RANDOM = 'dword ptr fs:[0x109]'


def ah0_branch(code, entry, md, depth=0):
    """The instructions of the AH = 0 branch of the script at ``entry`` (a list), or None when it is not a plain dispatch."""
    head = list(md.disasm(code[entry:entry + 16], entry))
    if len(head) < 2:
        return None
    first, second = head[0], head[1]
    if first.mnemonic == 'test' and first.op_str == 'ah, ah' and second.mnemonic == 'je':
        start = int(second.op_str, 16)
    elif first.mnemonic == 'test' and first.op_str == 'ah, ah' and second.mnemonic == 'jne':
        start = second.address + second.size
    elif first.mnemonic == 'cmp' and first.op_str == 'ah, 1' and second.mnemonic == 'jne' and depth == 0:
        return ah0_branch(code, int(second.op_str, 16), md, depth + 1)
    elif first.mnemonic == 'cmp' and first.op_str == 'ah, 1' and second.mnemonic == 'je':
        start = second.address + second.size   # AH = 0 falls through to what follows (a «ret» for the switches)
    else:
        return None
    out, pc = [], start
    while len(out) < 64:
        ins = next(md.disasm(code[pc:pc + 16], pc), None)
        if ins is None:
            return None
        out.append(ins)
        if ins.mnemonic == 'ret':
            return out
        if ins.mnemonic == 'jmp':
            pc = int(ins.op_str, 16)
            continue
        if ins.mnemonic.startswith('j'):
            return out + [None]   # a conditional jump: not a straight branch
        pc = ins.address + ins.size
    return None


def classify(game):
    templates = json.loads((ROOT / 'assets/imported/templates.json').read_text(encoding='utf-8'))['armies']
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    result = {}
    for n in range(6):
        dat = f'ARMY__0{n}.DAT'
        code = (game / f'ARMY__0{n}.WRK').read_bytes()
        random, other = {}, {}
        for entry in sorted({t['wrk_entry_offset'] for t in templates[dat]['templates']}):
            branch = ah0_branch(code, entry, md)
            key = f'{entry:x}'
            if branch is None or branch[-1] is None:
                other[key] = 'branch'
                continue
            calls = [i.op_str for i in branch if i.mnemonic == 'call']
            foreign = sorted({c for c in calls if c != RANDOM and c not in RECORD_ONLY})
            if foreign:
                other[key] = ' '.join(c.replace('dword ptr ', '') for c in foreign)
            else:
                random[key] = calls.count(RANDOM)
        result[dat] = {'random': random, 'other': other}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--write', type=Path)
    args = parser.parse_args()
    table = {'source': 'tools/wrk_init_random.py: AH = 0 branches of ARMY__0n.WRK', 'armies': classify(args.game)}
    text = json.dumps(table, ensure_ascii=False, indent=1) + '\n'
    if args.write:
        args.write.write_text(text, encoding='utf-8')
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
