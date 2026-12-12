#!/usr/bin/env python3
"""Translate the procedures of a range of LE:1 (NORWIND.EXE) into C# one instruction for one statement and verify them against the original x86 in Unicorn.

The procedures are the ret-ended chunks of the range that use only the supported instructions (MOV/MOVZX/MOVSX/LEA, the ALU, shifts, MUL/DIV, PUSH/POP, jumps inside the
procedure, CALL, the string instructions, no interrupts/ports/FPU/segment overrides). The memory is a fixed function of the address (scripts/X86Runtime.cs) until written;
the calls to procedures that are not translated are recorded stubs (EAX, ECX, EDX from a mix of the target and the number of the call). Every procedure runs on INPUTS generated
register sets; the fixture keeps the addresses, the valid inputs (the original returned without a fault within the limit) and the SHA-256 of registers, CF/ZF/SF, memory writes and
calls. tests/BlockPortChecks.cs repeats the inputs on the generated C# and compares.

  python tools/xlate_x86.py --game <dir> --name Pixel --start 12E12 --end 1E133 --skip tests/fixtures/pixel-shuffles.json --out scripts/OriginalBlockPixel.cs --fixture tests/fixtures/block-pixel.json"""
import argparse, os
import hashlib
import json
import struct
from pathlib import Path
import capstone
from capstone.x86 import X86_OP_REG, X86_OP_IMM, X86_OP_MEM
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_READ_UNMAPPED, UC_HOOK_MEM_WRITE_UNMAPPED, UC_HOOK_MEM_FETCH_UNMAPPED, UC_HOOK_INTR, UC_HOOK_INSN, UcError
from unicorn.x86_const import *
from analyze_executable import analyze

OFF = 0x40000000
INPUTS = 24
SENTINEL = 0x7ffffff0
EXTREME = [0, 1, 0x7f, 0x80, 0xff, 0x7fff, 0x8000, 0xffff, 0x7fffffff, 0x80000000, 0xffffffff, 0xfffffffe]
STACK = 0x20000000
REGS = {'eax': (0, 32, 0), 'ecx': (1, 32, 0), 'edx': (2, 32, 0), 'ebx': (3, 32, 0), 'esp': (4, 32, 0), 'ebp': (5, 32, 0), 'esi': (6, 32, 0), 'edi': (7, 32, 0),
        'ax': (0, 16, 0), 'cx': (1, 16, 0), 'dx': (2, 16, 0), 'bx': (3, 16, 0), 'bp': (5, 16, 0), 'si': (6, 16, 0), 'di': (7, 16, 0),
        'al': (0, 8, 0), 'cl': (1, 8, 0), 'dl': (2, 8, 0), 'bl': (3, 8, 0), 'ah': (0, 8, 1), 'ch': (1, 8, 1), 'dh': (2, 8, 1), 'bh': (3, 8, 1)}
JCC = {'jecxz': 's.R[1] == 0', 'jcxz': '(s.R[1] & 0xffff) == 0', 'je': 's.Zf', 'jne': '!s.Zf', 'jb': 's.Cf', 'jae': '!s.Cf', 'jbe': '(s.Cf || s.Zf)', 'ja': '(!s.Cf && !s.Zf)', 'js': 's.Sf', 'jns': '!s.Sf',
       'jl': '(s.Sf != s.Of)', 'jge': '(s.Sf == s.Of)', 'jle': '(s.Zf || s.Sf != s.Of)', 'jg': '(!s.Zf && s.Sf == s.Of)', 'jo': 's.Of', 'jno': '!s.Of'}
ALU = {'add': 'X86.Add(s, {a}, {b}, {n})', 'sub': 'X86.Sub(s, {a}, {b}, {n})', 'adc': 'X86.Add(s, {a}, {b}, {n}, s.Cf ? 1u : 0u)', 'sbb': 'X86.Sub(s, {a}, {b}, {n}, s.Cf ? 1u : 0u)',
       'and': 'X86.Logic(s, {a} & {b}, {n})', 'or': 'X86.Logic(s, {a} | {b}, {n})', 'xor': 'X86.Logic(s, {a} ^ {b}, {n})'}
SEGS = {'es': 0, 'cs': 1, 'ss': 2, 'ds': 3, 'fs': 4, 'gs': 5}
SHIFT = {'shl': 'Shl', 'sal': 'Shl', 'shr': 'Shr', 'sar': 'Sar', 'rol': 'Rol', 'ror': 'Ror', 'rcl': 'Rcl', 'rcr': 'Rcr'}


class Unsupported(Exception): pass
WHY = {}   # the mnemonic that stopped a procedure -> bytes of the procedures it cost (XLATE_WHY=1 prints it)


def chunks(code, start, end):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32); md.detail = True; out = []; cur = []
    for i in md.disasm(code[start:end], start):
        cur.append(i)
        if i.mnemonic in ('ret', 'retf'): out.append(cur); cur = []
    # Some functions end with a backward branch after their last RET (3E77).
    # Include that continuation only for an explicitly selected entry.
    if (cur and start in ENTRIES and cur[-1].mnemonic == 'jmp'
            and cur[-1].operands[0].type == X86_OP_IMM
            and start <= cur[-1].operands[0].imm < cur[0].address):
        out.append(cur)
    return md, out


SKIPSEG = [False]
ENTRIES = []   # --entry: the entry points of the procedure when it starts inside the range (a label before it is only a jump target)
MERGEJCC = [False]   # --mergejcc: a conditional jump to the first instruction of another chunk joins the chunks into one procedure (not a tail call)


class Translator:
    def __init__(self, md, starts): self.md = md; self.starts = starts

    def reg(self, op): return REGS[self.md.reg_name(op.reg)]

    def seg(self, op): return SEGS.get(self.md.reg_name(op.reg)) if op.type == X86_OP_REG else None

    def addr(self, op):
        m = op.mem
        parts = []
        if m.segment != 0:
            k = SEGS.get(self.md.reg_name(m.segment))
            if k is None or k == 1: raise Unsupported('segment')
            parts.append(f's.SegBase[{k}]')
        if m.base: parts.append(f's.R[{REGS[self.md.reg_name(m.base)][0]}]'); assert REGS[self.md.reg_name(m.base)][1] == 32
        if m.index: parts.append(f's.R[{REGS[self.md.reg_name(m.index)][0]}] * {m.scale}u'); assert REGS[self.md.reg_name(m.index)][1] == 32
        if m.disp or not parts: parts.append(f'0x{m.disp & 0xffffffff:x}u')
        return 'unchecked(' + ' + '.join(parts) + ')'

    def rd(self, op, n):
        if self.seg(op) is not None: return f's.Seg[{self.seg(op)}]'
        if op.type == X86_OP_REG:
            r, bits, hi = self.reg(op); return f's.G8h({r})' if hi else f's.G{bits}({r})'
        if op.type == X86_OP_IMM: return f'0x{op.imm & ((1 << n) - 1):x}u'
        if op.type == X86_OP_MEM: return f's.M.Read{n}({self.addr(op)})'
        raise Unsupported('operand')

    def wr(self, op, n, expr):
        if self.seg(op) is not None:
            if self.seg(op) == 1: raise Unsupported('cs')
            if SKIPSEG[0]: return f'_ = ({expr}) & 0xffffu;   // the load of the selector is not carried out (Unicorn cannot load the null selector: --skipseg)'
            return f's.Seg[{self.seg(op)}] = ({expr}) & 0xffffu;'
        if op.type == X86_OP_REG:
            r, bits, hi = self.reg(op)
            return f's.S8h({r}, {expr});' if hi else f's.S{bits}({r}, {expr});'
        if op.type == X86_OP_MEM:
            cast = {8: '(byte)', 16: '(ushort)', 32: ''}[n]; return f's.M.Write{n}({self.addr(op)}, {cast}({expr}));'
        raise Unsupported('operand')

    def size(self, i, k=0):
        op = i.operands[k]
        return op.size * 8 if op.type != X86_OP_IMM else i.operands[0].size * 8

    def translate(self, i, names):
        m = i.mnemonic; ops = i.operands; L = []
        pre = m.split(' ')[0]
        if m in ('mov',):
            n = ops[0].size * 8; L.append(self.wr(ops[0], n, self.rd(ops[1], n)))
        elif m in ('movzx', 'movsx'):
            n = ops[1].size * 8; v = self.rd(ops[1], n)
            if m == 'movsx': v = f'(uint)(int)(' + {8: 'sbyte', 16: 'short'}[n] + f')({v})'
            L.append(self.wr(ops[0], ops[0].size * 8, v))
        elif m == 'lea': L.append(self.wr(ops[0], 32, self.addr(ops[1])))
        elif m == 'lsl':   # the limit of a segment (flat model): all ones, ZF = 1 (the selector is valid); the oracle does the same under --skipseg
            if not SKIPSEG[0]: raise Unsupported('lsl')
            L.append(self.wr(ops[0], 32, '0xffffffffu')); L.append('s.Zf = true;')
        elif m == 'les':   # the register gets the offset, ES the selector word after it (under --skipseg the selector is not loaded)
            L.append(self.wr(ops[0], 32, f's.M.Read32({self.addr(ops[1])})'))
            if SKIPSEG[0]: L.append(f'_ = s.M.Read16(unchecked({self.addr(ops[1])} + 4u));')
            else: L.append(f's.Seg[0] = s.M.Read16(unchecked({self.addr(ops[1])} + 4u));')
        elif m in ALU:
            n = ops[0].size * 8; e = ALU[m].format(a=self.rd(ops[0], n), b=self.rd(ops[1], n), n=n); L.append(self.wr(ops[0], n, e))
        elif m == 'cmp': n = ops[0].size * 8; L.append(f'X86.Sub(s, {self.rd(ops[0], n)}, {self.rd(ops[1], n)}, {n});')
        elif m == 'test': n = ops[0].size * 8; L.append(f'X86.Logic(s, {self.rd(ops[0], n)} & {self.rd(ops[1], n)}, {n});')
        elif m in ('inc', 'dec', 'neg'):
            n = ops[0].size * 8; L.append(self.wr(ops[0], n, f'X86.{m.capitalize()}(s, {self.rd(ops[0], n)}, {n})'))
        elif m == 'not': n = ops[0].size * 8; L.append(self.wr(ops[0], n, f'~{self.rd(ops[0], n)}'))
        elif m in SHIFT:
            n = ops[0].size * 8; c = self.rd(ops[1], 8) if ops[1].type != X86_OP_IMM else f'0x{ops[1].imm & 0xff:x}u'
            L.append(self.wr(ops[0], n, f'X86.{SHIFT[m]}(s, {self.rd(ops[0], n)}, {c}, {n})'))
        elif m in ('bsf', 'bsr'):
            n = ops[0].size * 8; L.append(self.wr(ops[0], n, f'X86.{"Bsf" if m == "bsf" else "Bsr"}(s, {self.rd(ops[1], n)}, {self.rd(ops[0], n)}, {n})'))
        elif m in ('bt', 'bts', 'btr', 'btc'):
            n = ops[0].size * 8
            if ops[0].type == X86_OP_MEM and ops[1].type != X86_OP_IMM:   # a bit string: the register is a signed bit offset from the operand address
                lg = {16: 4, 32: 5}[n]; cast = '(short)' if n == 16 else '(int)'
                upd = {'bt': None, 'bts': 'a | (1u << (int)b)', 'btr': 'a & ~(1u << (int)b)', 'btc': 'a ^ (1u << (int)b)'}[m]
                w = f's.M.Write{n}(ad, ' + ('(ushort)' if n == 16 else '') + f'({upd}));' if upd else ''
                L.append(f'{{ int k = {cast}{self.rd(ops[1], n)}; uint ad = unchecked({self.addr(ops[0])} + (uint)((k >> {lg}) * {n // 8})); uint a = s.M.Read{n}(ad), b = (uint)k & {n - 1}u; s.Cf = ((a >> (int)b) & 1) != 0; {w} }}')
                continue_ = True
            else: continue_ = False
            if continue_: return L
            n = ops[0].size * 8; off = f'0x{ops[1].imm & (n - 1):x}u' if ops[1].type == X86_OP_IMM else f'({self.rd(ops[1], n)} & {n - 1}u)'
            upd = {'bt': None, 'bts': 'a | (1u << (int)b)', 'btr': 'a & ~(1u << (int)b)', 'btc': 'a ^ (1u << (int)b)'}[m]
            L.append(f'{{ uint a = {self.rd(ops[0], n)}, b = {off}; s.Cf = ((a >> (int)b) & 1) != 0; ' + (self.wr(ops[0], n, upd) if upd else '') + ' }')
        elif m == 'cmc': L.append('s.Cf = !s.Cf;')
        elif m in ('cli', 'sti', 'cld', 'std'):
            flag = 'If' if m in ('cli', 'sti') else 'Df'
            L.append(f's.{flag} = {"true" if m in ("sti", "std") else "false"};')
        elif m in ('aaa', 'aas', 'daa', 'das'):
            adjust = 'AdjustAscii' if m.startswith('a') else 'AdjustDecimal'
            L.append(f'X86.{adjust}(s, {"true" if m.endswith("s") else "false"});')
        elif m == 'pushfd': L.append('s.Push(s.Flags);')
        elif m == 'pushf': L.append('s.Push16(s.Flags);')
        elif m == 'popfd': L.append('s.SetFlags(s.Pop());')
        elif m == 'popf': L.append('s.PopFlags16();')
        elif m == 'xchg':
            n = ops[0].size * 8; L.append(f'{{ uint t = {self.rd(ops[0], n)}; {self.wr(ops[0], n, self.rd(ops[1], n))} {self.wr(ops[1], n, "t")} }}')
        elif m == 'push':
            n = 16 if 0x66 in i.prefix else 32
            push = 'Push16' if n == 16 else 'Push'
            L.append(f's.{push}({self.rd(ops[0], n)});')
        elif m == 'pop':
            n = 16 if 0x66 in i.prefix else 32
            L.append(self.wr(ops[0], n, 's.Pop16()' if n == 16 else 's.Pop()'))
        elif m == 'pushal': L.append('s.PushAll();')
        elif m == 'popal': L.append('s.PopAll();')
        elif m.startswith('set') and m[3:] in ('e', 'ne', 'b', 'ae', 'be', 'a', 's', 'ns', 'l', 'ge', 'le', 'g', 'o', 'no'):
            cond = JCC['j' + m[3:]]; L.append(self.wr(ops[0], 8, f'({cond} ? 1u : 0u)'))
        elif m == 'mul': L.append(f'X86.Mul(s, {self.rd(ops[0], ops[0].size * 8)}, {ops[0].size * 8});')
        elif m == 'div': L.append(f'X86.Div(s, {self.rd(ops[0], ops[0].size * 8)}, {ops[0].size * 8});')
        elif m == 'idiv': L.append(f'X86.Idiv(s, {self.rd(ops[0], ops[0].size * 8)}, {ops[0].size * 8});')
        elif m == 'imul':
            if len(ops) == 1: L.append(f'X86.Imul1(s, {self.rd(ops[0], ops[0].size * 8)}, {ops[0].size * 8});')
            else:
                n = ops[0].size * 8; a, b = (ops[0], ops[1]) if len(ops) == 2 else (ops[1], ops[2])
                bi = f'0x{ops[-1].imm & 0xffffffff:x}u' if ops[-1].type == X86_OP_IMM else self.rd(b, n)
                L.append(self.wr(ops[0], n, f'X86.Imul(s, {self.rd(a, n)}, {bi}, {n})'))
        elif m == 'cdq': L.append('X86.Cdq(s);')
        elif m == 'cwde': L.append('X86.Cwde(s);')
        elif m == 'clc': L.append('s.Cf = false;')
        elif m == 'stc': L.append('s.Cf = true;')
        elif m == 'nop': pass
        elif pre in ('rep', 'repe', 'repne'): 
            base = m.split(' ')[1]; rep = 'true'
            if base.startswith('movs'): L.append(f'X86.Movs(s, {self.sz(base)}, true);')
            elif base.startswith('stos'): L.append(f'X86.Stos(s, {self.sz(base)}, true);')
            elif base.startswith('scas'): L.append(f'X86.Scas(s, {self.sz(base)}, {1 if pre == "repe" else 2});')
            else: raise Unsupported(m)
        elif m.startswith('movs') and len(m) == 5: L.append(f'X86.Movs(s, {self.sz(m)}, false);')
        elif m.startswith('stos') and len(m) == 5: L.append(f'X86.Stos(s, {self.sz(m)}, false);')
        elif m.startswith('lods') and len(m) == 5: L.append(f'X86.Lods(s, {self.sz(m)});')
        elif m.startswith('scas') and len(m) == 5: L.append(f'X86.Scas(s, {self.sz(m)}, 0);')
        elif m in JCC:
            t = ops[0].imm
            if t in names['local']: L.append(f'if ({JCC[m]}) goto L{t:X};')
            else: L.append(f'if ({JCC[m]}) {{ ' + self.callto(t, names, tail=True) + ' return; }')
        elif m == 'jmp':
            if ops[0].type != X86_OP_IMM:
                L.append(f's.W.Call({self.rd(ops[0], 32)}, s); s.R[4] += 4; return;'); names['indirect'].add(i.address); return L
            t = ops[0].imm
            if t in names['local']: L.append(f'goto L{t:X};')
            else: L.append(self.callto(t, names, tail=True) + ' return;')
        elif m == 'call':
            if ops[0].type != X86_OP_IMM:
                L.append(f's.W.Call({self.rd(ops[0], 32)}, s);'); names['indirect'].add(i.address)
            else: L.append(self.callto(ops[0].imm, names))
        elif m == 'in':
            n = ops[0].size * 8; port = self.rd(ops[1], 16) if ops[1].type == X86_OP_REG else f'0x{ops[1].imm & 0xff:x}'
            L.append(self.wr(ops[0], n, f's.W.In((ushort)({port}), {n // 8}, s)'))
        elif m == 'out':
            n = ops[1].size * 8; port = self.rd(ops[0], 16) if ops[0].type == X86_OP_REG else f'0x{ops[0].imm & 0xff:x}'
            L.append(f's.W.Out((ushort)({port}), {n // 8}, {self.rd(ops[1], n)}, s);')
        elif m == 'int':
            L.append(f's.W.Int(0x{ops[0].imm & 0xff:x}, s);')
        elif m == 'ret':
            L.append(f's.R[4] += {4 + (ops[0].imm if ops else 0)}; return;')
        elif m == 'loop':
            t = ops[0].imm
            if t not in names['local']: raise Unsupported('loop outside')
            L.append(f's.R[1]--; if (s.R[1] != 0) goto L{t:X};')
        else: raise Unsupported(m)
        return L

    @staticmethod
    def sz(m): return {'b': 1, 'w': 2, 'd': 4}[m[-1]]

    def callto(self, t, names, tail=False):
        if t in names['functions']: return f'F{t:X}(s);' if tail else f's.R[4] -= 4; F{t:X}(s);'
        names['outside'].add(t); return f's.W.Call(0x{t:x}, s);'


class Group:
    def __init__(self, instrs, entries):
        self.instrs = instrs; self.entries = entries; self.start = instrs[0].address; self.end = instrs[-1].address + instrs[-1].size
        spans = []
        for i in instrs:
            if spans and i.address <= spans[-1][1]: spans[-1][1] = max(spans[-1][1], i.address + i.size)
            else: spans.append([i.address, i.address + i.size])
        self.spans = spans


def build(code, start, end, skip, inside=None):
    md, cs = chunks(code, start, end)
    cs = [c for c in cs if c[0].address not in skip and (inside is None or inside(c[0].address))]
    owner = {}
    for n, c in enumerate(cs):
        for i in c: owner[i.address] = n
    parent = list(range(len(cs)))
    def find(x):
        while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for n, c in enumerate(cs):
        for i in c:
            if (i.mnemonic in JCC or i.mnemonic in ('jmp', 'loop')) and i.operands and i.operands[0].type == X86_OP_IMM:
                t = i.operands[0].imm
                if t in owner and owner[t] != n and (t != cs[owner[t]][0].address or (MERGEJCC[0] and i.mnemonic in JCC)): parent[find(n)] = find(owner[t])
    members = {}
    for n in range(len(cs)): members.setdefault(find(n), []).append(n)
    extra = {}
    for n, c in enumerate(cs):
        for i in c:
            if i.mnemonic in ('call', 'jmp') or i.mnemonic in JCC:
                if i.operands and i.operands[0].type == X86_OP_IMM:
                    t = i.operands[0].imm
                    if t in owner and t != cs[owner[t]][0].address and (i.mnemonic == 'call' or find(owner[t]) != find(n)): extra.setdefault(find(owner[t]), set()).add(t)
    tr = Translator(md, set()); good = {}
    for ns in members.values():
        instrs = sorted([i for n in ns for i in cs[n]], key=lambda x: x.address); entries = sorted({cs[n][0].address for n in ns} | extra.get(find(ns[0]), set()))
        local = {i.address for i in instrs}
        if ENTRIES and any(e in local for e in ENTRIES): entries = sorted(e for e in ENTRIES if e in local)
        why = None
        try:
            for i in instrs:
                why = i.mnemonic; tr.translate(i, {'functions': set(), 'outside': set(), 'local': local, 'indirect': set()})
        except (Unsupported, KeyError, IndexError, AssertionError) as e:
            key = (why, str(e)[:30]); WHY[key] = WHY.get(key, 0) + sum(i.size for i in instrs); continue
        g = Group(instrs, entries)
        for e in entries: good[e] = g
    if os.environ.get('XLATE_WHY'): print('WHY', sorted(WHY.items(), key=lambda kv: -kv[1])[:25], flush=True)
    return md, tr, good


def emit(tr, good, name, tails=frozenset()):
    # tails: the call targets that lie inside the translated code itself; reaching one by falling through or by a jump is the call of an outside procedure that returns (the oracle's hook does the same)
    names = {'functions': set(good), 'outside': set(), 'local': set(), 'indirect': set()}; w = []; done = set()
    for e0, g in sorted(good.items()):
        if id(g) in done: continue
        done.add(id(g)); entries = sorted(e for e, x in good.items() if x is g)
        local = {i.address for i in g.instrs}; names['local'] = local; targets = set(entries)
        for i in g.instrs:
            if (i.mnemonic in JCC or i.mnemonic in ('jmp', 'loop')) and i.operands[0].type == X86_OP_IMM and i.operands[0].imm in local: targets.add(i.operands[0].imm)
        body = []
        for i in g.instrs:
            if i.address in targets: body.append(f'    L{i.address:X}: ;')
            if i.address in tails and i.address not in good:
                body.append(f'        s.W.Call(0x{i.address:x}, s); s.R[4] += 4; return;'); names['outside'].add(i.address); continue
            for l in tr.translate(i, names): body.append('        ' + l)
        first = entries[0]
        if len(entries) == 1 and g.instrs[0].address == first:
            w.append(f'    public static void F{first:X}(X86State s)'); w.append('    {'); w += body; w.append('    }'); w.append('')
        else:
            w.append(f'    private static void G{g.start:X}(X86State s, uint entry)'); w.append('    {'); w.append('        switch (entry)'); w.append('        {')
            for e in entries: w.append(f'            case 0x{e:x}: goto L{e:X};')
            w.append('        }')
            w += body; w.append('    }'); w.append('')
            for e in entries: w.append(f'    public static void F{e:X}(X86State s) => G{g.start:X}(s, 0x{e:x});'); 
            w.append('')
    return w, names['outside']


UCREG = {'eax': UC_X86_REG_EAX, 'ecx': UC_X86_REG_ECX, 'edx': UC_X86_REG_EDX, 'ebx': UC_X86_REG_EBX, 'esp': UC_X86_REG_ESP, 'ebp': UC_X86_REG_EBP, 'esi': UC_X86_REG_ESI, 'edi': UC_X86_REG_EDI}


def indirect_specs(md, good):
    out = {}
    for g in good.values():
        for i in g.instrs:
            if i.mnemonic in ('call', 'jmp') and i.operands and i.operands[0].type != X86_OP_IMM:
                op = i.operands[0]
                if op.type == X86_OP_REG: spec = ('reg', UCREG[md.reg_name(op.reg)])
                else:
                    m = op.mem; spec = ('mem', UCREG[md.reg_name(m.base)] if m.base else None, UCREG[md.reg_name(m.index)] if m.index else None, m.scale, m.disp & 0xffffffff)
                out[i.address] = (i.size, spec, i.mnemonic)
    return out


def mix(t, n):
    x = (t * 0x9E3779B1 + n * 0x85EBCA6B + 7) & 0xffffffff or 1; v = []
    for _ in range(3): x ^= (x << 13) & 0xffffffff; x ^= x >> 17; x ^= (x << 5) & 0xffffffff; v.append(x)
    return v


SEED_POOL = 0x30000000; SEED_LIST = 0x30002000


def seeds(k):
    """Globals of the walkers of the object chains (LE:1 1D227..1D616), seeded identically for the oracle and the C# replay (tests/BlockPortChecks.cs, SeedFor): the pool base [6AA], two participants whose chains
    of 1..3 records of 40h bytes start at [97Ah+0Eh] and end at [97Ah+9] (step F5h), the number of participants [6C6], the list of the dynamic objects (22h bytes) [6B2]..[19E0], the count [ED10]."""
    n = 1 + k % 3; m = 1 + k % 4; out = [(0x6aa, 4, SEED_POOL), (0x6c6, 1, 1 + k % 2), (0x6b2, 4, SEED_LIST), (0x19e0, 4, SEED_LIST + 0x22 * m), (0xed10, 4, 1 + k % 2)]
    for q in range(2): out += [(0x97a + 0xf5 * q + 9, 4, 0x40 * n), (0x97a + 0xf5 * q + 0xe, 4, 0)]
    for i in range(n): out.append((SEED_POOL + 0x40 * i + 0x10, 4, 0x40))
    return out


SEED_VERTICES = 0x30004000
SEED_PLANES = 0x30010000
SEED_RECORD = 0x30006000


def seeds_list(k):
    """The list of the 52h-byte records at DS:1F45 that 21BA4 walks (LE:1 21BA4..21CA0): 0..2 records with a nonzero first dword, then a zero dword; ESI is the offset of an object in the pool (40h apart), EBX/ECX/EDX small.
    Returns the seeds (the chains of `seeds` and the list) and the overrides of the registers."""
    n = k % 3
    a, b, o = k % 4, (k // 2) % 3, 0x30000000 + 0x40 * (k % 2)
    out = seeds(k) + [(0x1f45 + 0x52 * i, 4, 0x01010101 + i) for i in range(n)] + [(0x1f45 + 0x52 * n, 4, 0), (0x1f31, 4, k % 4), (o + 3, 1, a), (o + 0x1b, 1, b)]
    if n and k % 5 < 3:
        out.append((0x1f45 + 0x52 * (n - 1), 4, 0x01010000 | a | (b << 8)))
    return out, {5: 0x40 * (k % 2)}


def seeds_ddc(k):
    """The state byte DS:DDC6 (0..4) and a record at SEED_RECORD whose dword +24h is a function of k, EDI = the record (LE:1 1C9ED..1CA3A, 1CA3A..1CAC0)."""
    return seeds(k) + [(0xddc6, 1, k % 5), (0xddc7, 1, k % 3), (SEED_RECORD + 0x24, 4, 0x100 + k)], {6: SEED_RECORD}


def seeds_ovl(k):
    """The flags DS:9091/9092, the number of the armies [6C7], the buffer [6BF9] and a list of 1..3 eight-byte records at [18FE] ([1902] = their number) whose first byte has all the values 0..7 in its low bits (LE:1 14838..1495C)."""
    n = 1 + k % 3; base = 0x30009000
    out = seeds(k) + [(0x9091, 1, 0 if k % 5 == 0 else 1), (0x9092, 1, 0 if k % 4 == 0 else 1), (0x6c7, 1, 1 + k % 3), (0x6bf9, 4, 0x30008000), (0x18fe, 4, base), (0x1902, 4, n)]
    for i in range(n): out += [(base + 8 * i, 1, (k + 3 * i) & 0xff), (base + 8 * i + 1, 1, (k * 37 + i * 11) & 0xff)]
    return out, {}


def seeds_arm(k):
    """The participant record at DS:[ED2D] with the offsets +9 (end) and +0Eh (start) of a list of 1..3 records (stride [+10h] = 20h, fields +4 and +8 vary) in the pool, and EDI = a record whose dword +40h takes the values 8, 9, 48h, 0Ah (LE:1 230ED..23201)."""
    n = 1 + k % 3; part = 0x30020000; lst = 0x3000; pool = 0x30000000
    out = seeds(k) + [(0xed2d, 4, part), (part + 0xe, 4, lst), (part + 9, 4, lst + 0x20 * n)]
    for i in range(n): out += [(pool + lst + 0x20 * i + 4, 4, (0x1000 + (k * 97 + i * 31) % 0x400) * 4), (pool + lst + 0x20 * i + 8, 4, (0x800 + (k * 53 + i * 17) % 0x300) * 4), (pool + lst + 0x20 * i + 0x10, 4, 0x20)]
    out += [(SEED_RECORD + 0x40, 4, (8, 9, 0x48, 0xa)[k % 4])]
    return out, {6: SEED_RECORD}


def seeds_walk(k, zero=True):
    """The walkers of the chain of a participant that take the record of an object through ESI/EDI (LE:1 208AA..2095D, 2182F..218A8): the chains of `seeds` and a record at SEED_RECORD whose byte +0 is the participant (0 or 1) and the
    bytes +20h/+21h are small cells. Returns the seeds and the overrides of the registers (ESI = EDI = the record; for the even inputs EAX = EBX = 0, so that the mask test of 208AA passes)."""
    return seeds(k) + ([] if zero else [(0x18de, 4, 8), (0x18e2, 4, 8)]) + [(SEED_RECORD, 1, k % 2), (SEED_RECORD + 0x20, 1, 1 + k % 3), (SEED_RECORD + 0x21, 1, 2 + k % 2)], {5: SEED_RECORD, 6: SEED_RECORD, **({0: 0, 3: 0} if zero and k % 2 == 0 else {} if zero else {0: 13 + (k % 5) * 6, 3: 13 + (k % 3) * 9})}


def seeds_planes(k):
    """The scan of the planes of occupancy (LE:1 21A7D..21CA0): the chains of `seeds`, the size of the map [18DE]/[18E2] = 6 x 6, the base of the planes [18CE] and three planes of 36 dwords with the references (offsets in the
    pool, 40h apart) in every fourth cell. Returns the seeds and the overrides of the registers (EAX = the participant, ECX = the point, EDX = the size of the area)."""
    out = seeds(k) + [(0x18de, 4, 6), (0x18e2, 4, 6), (0x18ce, 4, SEED_PLANES)]
    n = 1 + k % 3
    for i in range(108): out.append((SEED_PLANES + 4 * i, 4, 0x40 * (i % n) if i % 4 == k % 4 else 0))
    return out, {0: k % 2, 1: (k % 3) | ((k % 2) << 8), 2: (1 + k % 3) | ((1 + k % 2) << 8)}


def seeds_vertices(k):
    """The list of the vertices that the polygon walkers read through ESI (LE:1 1D970..1DBA3): 1..4 steps of 4 bytes, the words at +4 are 0010h and the end mark 8000h comes after the last one. Returns the seeds and the value of ESI."""
    n = 1 + k % 4; out = [(SEED_VERTICES + 4 * j + 4, 2, 0x10) for j in range(n)] + [(SEED_VERTICES + 4 * n + 4, 2, 0x8000)]
    return out, SEED_VERTICES


def seeds_tile(k):
    """The stamp of a 14 x 14 tile of the map on the screen (LE:1 391B..3A74): the screen [68E], the tile map [18EE] (words 0..2), its width [18DE] = 16 and the point [1906]/[190A], the tile set [18F2]. Returns the seeds."""
    out = [(0x68e, 4, 0x30008000), (0x18ee, 4, 0x30002000), (0x18f2, 4, 0x30010000), (0x18de, 4, 16), (0x1906, 4, k % 3), (0x190a, 4, k % 2)]
    out += [(0x30002000 + 2 * i, 2, (i + k) % 3) for i in range(64)]
    return out


def seeds_rle(k):
    """The RLE sprite blit (LE:1 19466..194B1, the point comes from the kept stub 3EEA): the table of the rows [91AE + 4 * EBX], the screen [68E] and the data at ESI: per row two runs (a skip, then a literal 80h | n or the other way round) that sum up to the width. Returns the seeds and the overrides of the registers."""
    w = 2 + k % 6; rows = 1 + k % 3; out = [(0x68e, 4, 0x30008000), (0x64c, 4, 0x30020000)] + [(0x91ae + 4 * i, 4, 0x400 * i) for i in range(4)]
    d = 0x30009000; pos = 0
    for r in range(rows):
        a = 1 + (r + k) % (w - 1)
        for j, n in enumerate((a, w - a)):
            lit = (r + k + j) % 2 == 0
            out.append((d + pos, 1, (0x80 | n) if lit else n)); pos += 1
            if lit:
                for q in range(n): out.append((d + pos, 1, (k * 31 + r * 7 + j * 3 + q * 5) & 0xff)); pos += 1
    return out, {0: k % 5, 1: w, 2: rows, 3: k % 4, 5: d}


def seeds_blit(k):
    """The registers of the copy loops of the screen (rep movs between two buffers, a count of bytes per row, the rows and the stride): small counts, so that a loop ends, and two pointers into the memory of the check. Returns the overrides of the registers."""
    return {0: 1 + k % 12, 1: 1 + (k // 2) % 10, 2: 1 + k % 3, 3: k % 8, 5: 0x30008000 + 0x40 * (k % 4), 6: 0x30009000 + 0x40 * (k % 3)}


SEED_FMT = 0x30006000
SEED_AP = 0x30007000
SEED_ARGS = 0x30007100
SEED_STR = 0x30008000
SEED_OUT = 0x30009000
FMT_CONV = b'diuxXospPcSeEfgGFZ'


def seeds_fmt(k):
    """The formatter of one conversion of the printf of the runtime library (LE:1 0D1E..1166): EAX = the output buffer, EBX = the record of the specification (+4 the width left, +8 the precision or -1, +14h the flags, +15h the conversion character),
    EDX = the pointer to the cursor of the arguments (a dword that points at the next argument; the far pointers carry the selector 0), the strings at SEED_STR. Returns the seeds and the overrides of the registers."""
    conv = FMT_CONV[k % len(FMT_CONV)]; flags = (0, 1, 2, 4, 0x10, 0x20, 0x40, 0x80)[(k // 3) % 8] | (1 if k % 5 == 0 else 0)
    out = [(SEED_FMT + 4, 4, 3 + k % 9), (SEED_FMT + 8, 4, 0xffffffff if k % 3 == 0 else k % 6), (SEED_FMT + 0xc, 4, 0), (SEED_FMT + 0x14, 1, flags), (SEED_FMT + 0x15, 1, conv), (SEED_FMT + 0x16, 1, 0), (SEED_FMT + 0x17, 4, 0), (SEED_AP, 4, SEED_ARGS)]
    for i in range(8): out.append((SEED_ARGS + 4 * i, 4, (SEED_STR + k % 4) if (i == 0 and conv in b'sS') or (i % 2 == 0 and flags & 0x80) else 0 if i % 2 == 1 and flags & 0x80 else (k * 2654435761 + i * 40503) & 0xffffffff))
    text = b'Hello, world\x00'
    for i, c in enumerate(text): out.append((SEED_STR + i, 1, c))
    return out, {0: SEED_OUT, 2: SEED_AP, 3: SEED_FMT, 5: SEED_FMT}


def seeds_screen(address, k):
    """C35. Bounded buffers and lists for the remaining runtime and display routines."""
    base = 0x30010000
    if address in (0x1743, 0x177c, 0x179a):
        head = 0 if k % 4 == 0 else base
        return [(0x2de4, 4, head), (0x2de0, 4, head if address == 0x177c else 0),
                (base, 4, base+32), (base+4, 4, base+64), (base+32, 4, 0),
                (base+36, 4, base+96)], {0: base+64+32*(k % 3)}
    if address == 0x3e77:
        return [(0x68e, 4, base)], {1: 4*(1+k % 8), 2: 1+k % 4, 6: 0xfff8 if k % 2 else k*640}
    if address == 0x136d7:
        return [(base+14, 4, base+0x1000)], {5: base}
    if address == 0x1405b:
        return [(base, 2, 1), (base+2, 4, 28), (base+32, 2, k % 3),
                (base+34, 4, 32), (base+38, 4, 64)], {5: base}
    if address in (0x14cfa, 0x1cca6):
        return [(0x68e, 4, base), (0xa06f, 4, base+0x50000)], {}
    if address == 0x14fba:
        # Literal, repeat, split repeat header and continuation across calls.
        source = base+0x1000
        pixels = ([1, 0xc3, k], [2, 3, 4, 5], [0xc2], [k, 99])[k % 4]
        return ([(0x696, 4, base), (0x9185, 4, base), (0x9191, 4, base+2),
                 (0x9189, 4, base+0x2000), (0x918d, 4, k), (0x9195, 4, source+len(pixels)),
                 (0x91a9, 1, 2 if k % 4 == 3 else 0)]
                + [(source+j, 1, v) for j, v in enumerate(pixels)]), {5: source}
    if address == 0x1647c:
        return [(0x9b32, 4, base), (0x9b3a, 4, k+1), (0x9b36, 1, k % 9),
                (base, 4, 0x10000), (base+4, 4, 1), (base+8, 4, 2)], {2: base, 6: base+0x1000}
    if address == 0x15637:
        return [(0x9112, 4, k+1), (0x9116, 4, base), (base+k//2, 1, k)], {0: 0x8000+k}
    if address == 0x1d82b:
        return [], {1: 1+k, 2: k//2, 5: 1 if k % 2 else 0xffffffff, 6: base}
    raise ValueError(f'No screen seed for {address:X}')


def seeds_heap(k):
    """The list of the blocks of the heap of the runtime library (DS:2D44 = the head, DS:2D48 = the tail; a block: +0 size word, +4 previous, +8 next, +24h the pointer to the dword that holds the size): two blocks, some of them free (the size word = the dword + 2Ch). C#: SeedHeap."""
    n1, n2, p1, p2 = 0x30006000, 0x30006100, 0x30007000, 0x30007100; free1, free2 = k % 2 == 0, k % 3 == 0
    out = [(0x2d44, 4, 0 if k % 5 == 0 else n1), (0x2d48, 4, n1 if k % 2 else n2)]
    for n, p, v, f, prev, nxt in ((n1, p1, 0x100, free1, 0, n2 if k % 4 != 1 else 0), (n2, p2, 0x200, free2, n1, 0)):
        out += [(n + 0x24, 4, p), (p, 4, v), (n, 4, v + 0x2c if f else v + 1), (n + 4, 4, prev), (n + 8, 4, nxt)]
    return out, {}


def stack_args(address, k):
    """The arguments above the return address ([esp+4..]) of the procedures that read them (`--stack`): 8 small dwords, a function of the address and the number of the input (C#: StackArgs in tests/BlockPortChecks.cs)."""
    return [((address * 31 + k * 17 + i * 5) & 0x1f) for i in range(8)]


def inputs(address, k):
    x = (address * 0x9E3779B1 + k * 0x85EBCA6B + 99) & 0xffffffff or 1; v = []
    for _ in range(14): x ^= (x << 13) & 0xffffffff; x ^= x >> 17; x ^= (x << 5) & 0xffffffff; v.append(x)
    regs = []
    for j in range(7):
        c = v[j] & 7; r = v[7 + j]
        regs.append([r & 0xf, r & 0xff, r & 0x7f, (r & 0x3ffff) | 0x1000, r & 0xfff, r & 0x3fffffff, r, EXTREME[r % 12]][c] & 0xffffffff)
    return regs, v[13] & 7   # EAX ECX EDX EBX EBP ESI EDI, flags CF ZF SF


class Oracle:
    def __init__(self, code, outside, indirect=None, keep=frozenset(), segskip=None):
        self.segskip = segskip or {}; self.keep = keep; self.uc = Uc(UC_ARCH_X86, UC_MODE_32); self.outside = outside; self.indirect = indirect or {}
        size = (len(code) + 0xfff) & ~0xfff
        self.uc.mem_map(OFF, size); self.uc.mem_write(OFF, bytes(code)); self.uc.mem_map(STACK, 0x10000)
        self.uc.hook_add(UC_HOOK_MEM_READ_UNMAPPED | UC_HOOK_MEM_WRITE_UNMAPPED, self.fault); self.uc.hook_add(UC_HOOK_MEM_WRITE, self.on_write)
        self.uc.hook_add(UC_HOOK_CODE, self.on_code); self.uc.hook_add(UC_HOOK_INTR, self.on_int); self.uc.hook_add(UC_HOOK_INSN, self.on_in, None, 1, 0, UC_X86_INS_IN); self.uc.hook_add(UC_HOOK_INSN, self.on_out, None, 1, 0, UC_X86_INS_OUT); self.pages = []; self.cache = {}

    def ensure(self, address, size):
        for page in {address & ~0xfff, (address + size - 1) & ~0xfff}:
            try: self.uc.mem_read(page, 1)
            except UcError: self.fault(self.uc, 0, page, 1, 0, None)

    def fault(self, uc, access, address, size, value, data):
        page = address & ~0xfff
        if OFF <= page < OFF + 0x300000 or STACK <= page < STACK + 0x10000: return False
        if page not in self.cache: self.cache[page] = bytes(self.base(page + k) for k in range(0x1000))
        uc.mem_map(page, 0x1000); uc.mem_write(page, self.cache[page]); self.pages.append(page); return True

    @staticmethod
    def base(a): v = (a * 0x9E3779B1) & 0xffffffff; return ((v >> 16) & 0xff) ^ (v >> 24)

    def on_write(self, uc, access, address, size, value, data):
        if STACK <= address < STACK + 0x10000: return
        self.log += struct.pack('<IBI', address, size, value & 0xffffffff)

    EXCEPTIONS = {0, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14}   # CPU exceptions (divide error, invalid opcode, general protection, page fault ...) arrive at the same hook as the INT instruction

    def on_int(self, uc, number, data):
        if number in self.EXCEPTIONS:
            if os.environ.get('XLATE_DEBUG'): print('EXC', number, [hex(x) for x in self.trace])
            self.exc = True; uc.emu_stop(); return
        n = self.ncall; self.ncall += 1; e, c, d = mix(0x1000 + number, n); self.log += struct.pack('<cB', b'I', number)
        uc.reg_write(UC_X86_REG_EAX, e); uc.reg_write(UC_X86_REG_ECX, c); uc.reg_write(UC_X86_REG_EDX, d)
        f = uc.reg_read(UC_X86_REG_EFLAGS); uc.reg_write(UC_X86_REG_EFLAGS, (f & ~1) | (e & 1))

    def on_in(self, uc, port, size, data):
        # IN: a recorded stub as the INT: the value is the first number of the mix of the port and the number of the call
        n = self.ncall; self.ncall += 1; v = mix(0x2000 + port, n)[0]; self.log += struct.pack('<cHB', b'P', port, size)
        return v & {1: 0xff, 2: 0xffff, 4: 0xffffffff}[size]

    def on_out(self, uc, port, size, value, data):
        self.ncall += 1; self.log += struct.pack('<cHBI', b'O', port, size, value & {1: 0xff, 2: 0xffff, 4: 0xffffffff}[size])

    def on_code(self, uc, address, size, data):
        t = address - OFF; self.last = address; self.trace = (getattr(self, 'trace', []) + [t])[-40:]
        if t in self.segskip:   # a load of a segment register (the null selector breaks the flat model of Unicorn): skipped; the pop of a segment register only drops its dword
            size_, adj_ = self.segskip[t][:2]
            if adj_: uc.reg_write(UC_X86_REG_ESP, uc.reg_read(UC_X86_REG_ESP) + adj_)
            if len(self.segskip[t]) > 3:   # lsl: all ones in the register, ZF = 1
                uc.reg_write(self.segskip[t][3], 0xffffffff); uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) | 0x40)
            elif len(self.segskip[t]) > 2:   # les: the register gets the dword at the address
                dest_, spec_ = self.segskip[t][2]; a_ = (spec_[3] + (uc.reg_read(spec_[0]) if spec_[0] else 0) + (uc.reg_read(spec_[1]) * spec_[2] if spec_[1] else 0)) & 0xffffffff; self.ensure(a_, 4); uc.reg_write(dest_, struct.unpack('<I', bytes(uc.mem_read(a_, 4)))[0])
            uc.reg_write(UC_X86_REG_EIP, address + size_); return
        if t in self.indirect:
            sz, spec, mn = self.indirect[t]
            if spec[0] == 'reg': target = uc.reg_read(spec[1])
            else:
                a = spec[4] + (uc.reg_read(spec[1]) if spec[1] else 0) + (uc.reg_read(spec[2]) * spec[3] if spec[2] else 0); a &= 0xffffffff
                self.ensure(a, 4); target = struct.unpack('<I', bytes(uc.mem_read(a, 4)))[0]
            n = self.ncall; self.ncall += 1; e, c, d = mix(target, n); self.log += struct.pack('<cI', b'C', target)
            uc.reg_write(UC_X86_REG_EAX, e); uc.reg_write(UC_X86_REG_ECX, c); uc.reg_write(UC_X86_REG_EDX, d)
            if mn == 'call': uc.reg_write(UC_X86_REG_EIP, address + sz)
            else:
                esp = uc.reg_read(UC_X86_REG_ESP); ret = struct.unpack('<I', bytes(uc.mem_read(esp, 4)))[0]; uc.reg_write(UC_X86_REG_ESP, esp + 4); uc.reg_write(UC_X86_REG_EIP, ret)
            return
        if t in self.outside and address != self.entry:
            n = self.ncall; self.ncall += 1; e, c, d = mix(t, n); self.log += struct.pack('<cI', b'C', t)
            esp = uc.reg_read(UC_X86_REG_ESP); ret = struct.unpack('<I', bytes(uc.mem_read(esp, 4)))[0]
            if os.environ.get('XLATE_STUB'): print('STUB', hex(t), hex(esp), hex(ret), flush=True)
            if t not in self.keep: uc.reg_write(UC_X86_REG_EAX, e); uc.reg_write(UC_X86_REG_ECX, c); uc.reg_write(UC_X86_REG_EDX, d)
            uc.reg_write(UC_X86_REG_ESP, esp + 4); uc.reg_write(UC_X86_REG_EIP, ret)

    def reset(self):
        for p in self.pages: self.uc.mem_unmap(p, 0x1000)
        self.pages = []

    def run(self, address, regs, flags, seed=(), stack=(), ext_flags=False):
        uc = self.uc; self.log = bytearray(); self.ncall = 0; self.entry = OFF + address; self.exc = False; self.trace = []
        for r, v in zip((UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI), regs): uc.reg_write(r, v)
        for a_, n_, v_ in seed: self.ensure(a_, n_); uc.mem_write(a_, struct.pack('<I', v_)[:n_])
        uc.mem_write(STACK, bytes(0x10000)); esp = STACK + 0x8000; uc.mem_write(esp, struct.pack('<I', SENTINEL)); uc.reg_write(UC_X86_REG_ESP, esp)
        for i_, v_ in enumerate(stack): uc.mem_write(esp + 4 + 4 * i_, struct.pack('<I', v_))
        uc.reg_write(UC_X86_REG_EFLAGS, 2 | (flags & 1) | (((flags >> 1) & 1) << 6) | (((flags >> 2) & 1) << 7))
        try: uc.emu_start(OFF + address, SENTINEL, count=int(os.environ.get("XLATE_STEPS", "3000")))
        except UcError as e:
            if os.environ.get('XLATE_DEBUG') == f'{address:X}': print('UCERROR', e, hex(uc.reg_read(UC_X86_REG_EIP) - OFF), [hex(x) for x in getattr(self, 'trace', [])[-14:]], flush=True)
            self.reset(); return None
        if self.exc or uc.reg_read(UC_X86_REG_EIP) != SENTINEL:
            if os.environ.get('XLATE_DEBUG') == f'{address:X}': print('NORETURN exc', self.exc, 'eip', hex(uc.reg_read(UC_X86_REG_EIP)), 'err', getattr(self, 'err', None), flush=True)
            self.reset(); return None
        if os.environ.get('XLATE_TRACE') == f'{address:X}': print('TRACE', [hex(x) for x in self.trace], flush=True)
        f = uc.reg_read(UC_X86_REG_EFLAGS)
        out = struct.pack('<7I', *[uc.reg_read(r) for r in (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EBX, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_EDI)])
        self.reset()
        status = (f & 1) | ((f >> 5) & 6) | ((f >> 8) & 8)
        if ext_flags:
            status |= (f & 16) | ((f & 4) << 3) | ((f >> 3) & 192)
        return out + bytes([status]) + struct.pack('<I', len(self.log)) + self.log


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--game', type=Path, required=True); ap.add_argument('--name', required=True)
    ap.add_argument('--start', type=lambda x: int(x, 16), required=True); ap.add_argument('--end', type=lambda x: int(x, 16), required=True)
    ap.add_argument('--skip', type=Path, nargs='*', default=[]); ap.add_argument('--out', type=Path, required=True); ap.add_argument('--fixture', type=Path, required=True)
    ap.add_argument('--ext-flags', action='store_true', help='Also compare AF, PF, IF and DF')
    ap.add_argument('--seed', nargs='?', const='chains', default=None); ap.add_argument('--stack', action='store_true'); ap.add_argument('--skipseg', action='store_true'); ap.add_argument('--mergejcc', action='store_true'); ap.add_argument('--entry', type=lambda x: int(x, 16), nargs='*', default=[]); ap.add_argument('--keep', nargs='*', default=[]); ap.add_argument('--min-valid', type=int, default=4); ap.add_argument('--gaps', type=Path); ap.add_argument('--exclude', type=lambda x: int(x, 16), nargs='*', default=[]); a = ap.parse_args(); SKIPSEG[0] = a.skipseg; MERGEJCC[0] = a.mergejcc; ENTRIES[:] = a.entry
    _, code = analyze(a.game); code = bytes(code)
    skip = set()
    for f in a.skip: skip |= set(json.loads(f.read_text())['addresses'])
    inside = None
    if a.gaps:
        reg = json.loads(a.gaps.read_text())['regions']; iv = sorted((r['start'], r['end']) for r in reg if r['module'] == 'LE:1' and r['status'] == 'ported')
        inside = lambda x: not any(lo <= x < hi for lo, hi in iv)
    md, tr, good = build(code, a.start, a.end, skip, inside)
    for e in a.exclude:
        if e in good:
            g = good[e]
            for x in [k for k, v in good.items() if v is g]: del good[x]
    def callees(g):
        out = set()
        for i in g.instrs:
            if i.mnemonic in ('call', 'jmp') or i.mnemonic in JCC or i.mnemonic == 'loop':
                if i.operands and i.operands[0].type == X86_OP_IMM: out.add(i.operands[0].imm)
        return out
    cand = dict(good); bad = set()
    while True:
        good = {e: g for e, g in cand.items() if e not in bad}
        SKIPSEG[0] = a.skipseg; w, outside = emit(tr, good, a.name); w, outside = emit(tr, good, a.name, frozenset(outside)); segskip = ({i.address: (i.size, (2 if 0x66 in i.prefix else 4) if i.mnemonic == 'pop' else 0) for i in md.disasm(code[a.start:a.end], a.start) if (i.mnemonic == 'mov' and i.op_str.split(',')[0] in ('es', 'ds', 'fs', 'gs')) or (i.mnemonic == 'pop' and i.op_str in ('es', 'ds', 'fs', 'gs'))} if a.skipseg else {}); segskip.update({i.address: (i.size, 0, (UCREG[md.reg_name(i.operands[0].reg)], (UCREG[md.reg_name(i.operands[1].mem.base)] if i.operands[1].mem.base else None, UCREG[md.reg_name(i.operands[1].mem.index)] if i.operands[1].mem.index else None, i.operands[1].mem.scale, i.operands[1].mem.disp & 0xffffffff))) for i in md.disasm(code[a.start:a.end], a.start) if i.mnemonic == 'les'} if a.skipseg else {}); segskip.update({i.address: (i.size, 0, None, UCREG[md.reg_name(i.operands[0].reg)]) for i in md.disasm(code[a.start:a.end], a.start) if i.mnemonic == 'lsl'} if a.skipseg else {}); oracle = Oracle(code, outside, indirect_specs(md, good), frozenset(int(x, 16) for x in a.keep), segskip); valid = {}; outs = {}; failing = set()
        for addr in good:
            ok = []; hs = hashlib.sha256(); res = []
            for k in range(INPUTS):
                regs, fl = inputs(addr, k); sd = ()
                if a.seed == 'chains': sd = seeds(k)
                elif a.seed == 'vertices': sd, regs[5] = seeds_vertices(k)
                elif a.seed == 'arm':
                    sd, over = seeds_arm(k)
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed == 'ovl':
                    sd, over = seeds_ovl(k)
                elif a.seed == 'ddc':
                    sd, over = seeds_ddc(k)
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed == 'list':
                    sd, over = seeds_list(k)
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed in ('walk', 'rec'):
                    sd, over = seeds_walk(k, a.seed == 'walk')
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed == 'screen':
                    sd, over = seeds_screen(addr, k)
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed == 'heap':
                    sd, over = seeds_heap(k)
                elif a.seed == 'fmt':
                    sd, over = seeds_fmt(k)
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed == 'tile': sd = seeds_tile(k)
                elif a.seed == 'rle':
                    sd, over = seeds_rle(k)
                    for j_, v_ in over.items(): regs[j_] = v_
                elif a.seed == 'blit':
                    for j_, v_ in seeds_blit(k).items(): regs[j_] = v_
                elif a.seed == 'planes':
                    sd, over = seeds_planes(k)
                    for j_, v_ in over.items(): regs[j_] = v_
                r = oracle.run(addr, regs, fl, sd, stack_args(addr, k) if a.stack else (), ext_flags=a.ext_flags)
                if r is not None: ok.append(k); hs.update(r); res.append(r)
                if os.environ.get('XLATE_DEBUG') == f'{addr:X}': print('RUN', k, None if r is None else r.hex(), flush=True)
            if len(ok) >= a.min_valid: valid[addr] = (ok, hs.hexdigest()[:10]); outs[addr] = res
            else: failing.add(addr)
        # a failing procedure that calls a failing one may fail only because of it: only the roots go out
        roots = {e for e in failing if not (callees(good[e]) & (failing - {e}))} or failing
        print('iteration', len(good), 'failing', len(failing), 'roots', len(roots), flush=True)
        if os.environ.get('XLATE_WHY') and failing: print('FAILING', [f'{e:X}' for e in sorted(failing)], flush=True)
        if not failing: break
        bad |= roots
    digest = hashlib.sha256()
    for addr in sorted(good):
        for r in outs[addr]: digest.update(r)
    groups = {}
    for e, g in good.items(): groups[g.start] = [g.start, g.end]
    spans = sorted({(a_, b_) for g in good.values() for a_, b_ in g.spans})
    fixture = {'format_version': 1, 'seed': a.seed or False, 'stack': bool(a.stack), 'keep': sorted(int(x, 16) for x in a.keep), 'inputs': INPUTS, 'addresses': sorted(good), 'ranges': [list(x) for x in spans], 'valid': {f'{x:x}': sum(1 << k for k in valid[x][0]) for x in good},
               'per_function': {f'{x:x}': valid[x][1] for x in good}, 'outside': sorted(outside), 'sha256': digest.hexdigest()}
    if a.ext_flags: fixture['extended_flags'] = True
    a.fixture.write_text(json.dumps(fixture, indent=1) + '\n')
    lines = [f'// Generated by tools/xlate_x86.py from the procedures of LE:1 {a.start:X}..{a.end:X} of NORWIND.EXE (one statement per instruction; verified against the x86 in Unicorn, {a.fixture.as_posix()}).',
             'namespace Northwind;', '', f'/// <summary>Procedures of LE:1 {a.start:X}..{a.end:X} translated from the original instructions ({len(good)} procedures).</summary>', f'public static class OriginalBlock{a.name}', '{',
             '    public static readonly uint[] Addresses = [' + ', '.join(f'0x{x:x}' for x in sorted(good)) + '];', '', '    public static void Run(uint address, X86State s)', '    {', '        switch (address)', '        {']
    lines += [f'            case 0x{x:x}: F{x:X}(s); break;' for x in sorted(good)]
    lines += ['            default: throw new System.ArgumentException($"No procedure at {address:X}");', '        }', '    }', ''] + w + ['}']
    a.out.write_text('\n'.join(lines) + '\n')
    print(len(good), 'entries', len(groups), 'groups', sum(r[1] - r[0] for r in groups.values()), 'bytes;', len(outside), 'outside targets')


if __name__ == '__main__':
    main()
