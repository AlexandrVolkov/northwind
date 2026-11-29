#!/usr/bin/env python3
"""The pixel shuffles of LE:1 (16E19..17BDE and the like): 275 procedures made only of register moves, rotations, exchanges and a clear (MOV, ROR, XCHG, XOR, AND, CLC),
found in 12E12..1E133 by a linear sweep. This script (1) finds them in NORWIND.EXE, (2) writes the C# port scripts/OriginalPixelShuffles.cs generated from them (the instructions are
translated one for one) and (3) runs every procedure in Unicorn on 16 generated inputs (EAX..EDX and the flags CF/ZF/SF), the fixture keeps the addresses and the SHA-256 of the results
(tests/fixtures/pixel-shuffles.json); tests/PixelShuffleChecks.cs repeats the inputs and compares. OF is not compared (undefined for a rotation by more than one bit)."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
import capstone
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import *
from analyze_executable import analyze

START, END = 0x12e12, 0x1e133
REG32 = {'eax': 'g.Eax', 'ebx': 'g.Ebx', 'ecx': 'g.Ecx', 'edx': 'g.Edx'}
INPUTS = 16


def functions(code):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); out = []; cur = []
    for i in md.disasm(code[START:END], START):
        cur.append(i)
        if i.mnemonic == 'ret' and i.op_str == '':
            body = cur[:-1]
            if body and all('[' not in x.op_str and x.mnemonic in ('mov', 'ror', 'xchg', 'xor', 'and', 'clc') for x in body): out.append(cur)
            cur = []
    return out


def reg_info(name):
    """(get expression, set statement format, bits)"""
    if name in REG32: r = REG32[name]; return (r, r + ' = {v};', 32)
    base = {'ax': 'g.Eax', 'bx': 'g.Ebx', 'cx': 'g.Ecx', 'dx': 'g.Edx'}
    if name in base: r = base[name]; return (f'({r} & 0xffffu)', f'{r} = ({r} & 0xffff0000u) | (({{v}}) & 0xffffu);', 16)
    h8 = {'al': ('g.Eax', 0), 'ah': ('g.Eax', 8), 'bl': ('g.Ebx', 0), 'bh': ('g.Ebx', 8), 'cl': ('g.Ecx', 0), 'ch': ('g.Ecx', 8), 'dl': ('g.Edx', 0), 'dh': ('g.Edx', 8)}
    r, sh = h8[name]
    return (f'(({r} >> {sh}) & 0xffu)', f'{r} = ({r} & ~(0xffu << {sh})) | ((({{v}}) & 0xffu) << {sh});', 8)


def translate(f):
    lines = []
    for i in f[:-1]:
        ops = [x.strip() for x in i.op_str.split(',')] if i.op_str else []
        if i.mnemonic == 'mov':
            get = f'0x{int(ops[1], 0) & 0xffffffff:x}u' if ops[1][0].isdigit() else reg_info(ops[1])[0]; _, setf, _ = reg_info(ops[0]); lines.append(setf.format(v=get))
        elif i.mnemonic == 'xchg':
            ga, _, _ = reg_info(ops[0]); gb, _, _ = reg_info(ops[1]); _, sa, _ = reg_info(ops[0]); _, sb, _ = reg_info(ops[1])
            lines.append(f'{{ uint t = {ga}; {sa.format(v=gb)} {sb.format(v="t")} }}')
        elif i.mnemonic == 'ror':
            get, setf, bits = reg_info(ops[0]); n = int(ops[1], 0) & 0x1f
            if n % bits == 0 and n != 0 or n == 0: lines.append(f'g.Cf = (({get} >> {bits - 1}) & 1) != 0;' if n != 0 else '')
            else:
                k = n % bits
                lines.append(f'{{ uint v = {get}; uint r = ((v >> {k}) | (v << {bits - k})) & 0x{(1 << bits) - 1:x}u; {setf.format(v="r")} g.Cf = ((r >> {bits - 1}) & 1) != 0; }}')
        elif i.mnemonic == 'xor':
            assert ops[0] == ops[1]; _, setf, bits = reg_info(ops[0]); lines.append(setf.format(v='0u') + ' g.Zf = true; g.Sf = false; g.Cf = false;')
        elif i.mnemonic == 'and':
            assert ops[0] == ops[1]; get, _, bits = reg_info(ops[0]); lines.append(f'{{ uint v = {get}; g.Zf = v == 0; g.Sf = (v >> {bits - 1}) != 0; g.Cf = false; }}')
        elif i.mnemonic == 'clc': lines.append('g.Cf = false;')
        else: raise ValueError(i.mnemonic)
    return [l for l in lines if l]


def next_state(x):
    x ^= (x << 13) & 0xffffffff; x ^= x >> 17; x ^= (x << 5) & 0xffffffff; return x


def inputs(address, k):
    x = (address * 0x9E3779B1 + k * 0x85EBCA6B + 1) & 0xffffffff or 1; v = []
    for _ in range(5): x = next_state(x); v.append(x)
    return v


def run(uc, entry, vals):
    eax, ebx, ecx, edx, fl = vals; flags = 2 | (fl & 1) | ((fl >> 1 & 1) << 6) | ((fl >> 2 & 1) << 7)
    for r, v in ((UC_X86_REG_EAX, eax), (UC_X86_REG_EBX, ebx), (UC_X86_REG_ECX, ecx), (UC_X86_REG_EDX, edx)): uc.reg_write(r, v)
    uc.mem_write(0x200f00, struct.pack('<I', 0x300000)); uc.reg_write(UC_X86_REG_ESP, 0x200f00); uc.reg_write(UC_X86_REG_EFLAGS, flags)
    uc.emu_start(entry, 0x300000, count=100)
    f = uc.reg_read(UC_X86_REG_EFLAGS)
    return struct.pack('<4IB', *[uc.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX)], (f & 1) | (((f >> 6) & 1) << 1) | (((f >> 7) & 1) << 2))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--game', type=Path, required=True); ap.add_argument('--fixture', type=Path, required=True); ap.add_argument('--csharp', type=Path)
    a = ap.parse_args()
    _, code = analyze(a.game); fs = functions(code)
    uc = Uc(UC_ARCH_X86, UC_MODE_32); uc.mem_map(0, 0x400000); uc.mem_write(0, bytes(code[:0x240000]) if len(code) >= 0x240000 else bytes(code)); uc.mem_map(0x200000, 0x1000) if False else None
    digest = hashlib.sha256(); per = {}
    for f in fs:
        entry = f[0].address; h = hashlib.sha256()
        for k in range(INPUTS): out = run(uc, entry, inputs(entry, k)); h.update(out); digest.update(out)
        per[f'{entry:x}'] = h.hexdigest()[:10]
    fixture = {'format_version': 1, 'inputs': INPUTS, 'addresses': [f[0].address for f in fs], 'ends': [f[-1].address + 1 for f in fs], 'per_function': per, 'sha256': digest.hexdigest()}
    a.fixture.write_text(json.dumps(fixture, indent=1) + '\n')
    if a.csharp:
        w = ['// Generated by tools/verify_pixel_shuffles.py from the register-only procedures of LE:1 12E12..1E133 (the instructions are translated one for one; verified against the x86 in',
             '// Unicorn, tests/fixtures/pixel-shuffles.json, tests/PixelShuffleChecks.cs).', 'namespace Northwind;', '',
             '/// <summary>The pixel shuffles of LE:1: register moves, rotations and exchanges of EAX..EDX that arrange the bytes of a pixel group for the planes (CF, ZF, SF as the last instruction leaves them).</summary>',
             'public static class OriginalPixelShuffles', '{', '    public static readonly uint[] Addresses = [' + ', '.join(f'0x{x[0].address:x}' for x in fs) + '];', '',
             '    public static void Run(uint address, ActionRegs g)', '    {', '        switch (address)', '        {']
        for f in fs: w.append(f'            case 0x{f[0].address:x}: S{f[0].address:X}(g); break;')
        w += ['            default: throw new System.ArgumentException($"No pixel shuffle at {address:X}");', '        }', '    }', '']
        for f in fs:
            w.append(f'    private static void S{f[0].address:X}(ActionRegs g)'); w.append('    {')
            for l in translate(f): w.append('        ' + l)
            w.append('    }')
        w.append('}'); a.csharp.write_text('\n'.join(w) + '\n')
    print(len(fs), 'procedures', sum(f[-1].address + 1 - f[0].address for f in fs), 'bytes')


if __name__ == '__main__':
    main()
