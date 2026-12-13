"""LE:1 C88C..C8C9: the building action dispatcher (FS:41).

The caller's return address is an inline table of six relative handler offsets.
C88C reads the state (+14 & 7), sets or clears bit 2 of +0F for state 0, stores
the handler at [50E], skips the table (return address + 18h) and calls the
handler; ZF of the handler decides between C8C9 and C8E0. Unicorn runs the
original bytes on generated records and tables; the fixture keeps the inputs and
the observed results, tests/OriginalBuildingDispatchChecks.cs replays them."""
import argparse
import json
import random
import struct
from pathlib import Path

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EDI, UC_X86_REG_EBP, UC_X86_REG_ESI, UC_X86_REG_ESP,
                               UC_X86_REG_EIP)
from verify_campaign_marks import BASE, EXE_SHA256, machine

CALLER, TABLE, STUBS = 0x140000, 0x140005, 0x141000
RECORD, PARTICIPANT, SEEN, STACK = 0x5000, 0x6000, 0x7000, 0x80000
CASES = 800


def stub(k):
    # mov [7000], eax; mov [7004], ebx; mov [7008], edx; test ecx, ecx; ret
    return (b'\xa3' + struct.pack('<I', SEEN) + b'\x89\x1d' + struct.pack('<I', SEEN+4)
            + b'\x89\x15' + struct.pack('<I', SEEN+8) + b'\x85\xc9\xc3')


def generate(game):
    cpu = machine(game)
    for k in range(8):
        cpu.mem_write(STUBS + 0x20*k, stub(k))
    stops = {BASE+0xc8c9: 'C8C9', BASE+0xc8e0: 'C8E0'}
    cpu.hook_add(UC_HOOK_CODE, lambda uc, addr, *_: uc.emu_stop(), begin=BASE+0xc8c9, end=BASE+0xc8c9)
    cpu.hook_add(UC_HOOK_CODE, lambda uc, addr, *_: uc.emu_stop(), begin=BASE+0xc8e0, end=BASE+0xc8e0)
    rng = random.Random(0xc88c)
    cases = []
    for i in range(CASES):
        b14 = i % 256 if i < 256 else rng.randrange(256)
        b0f, b19 = rng.randrange(256), rng.randrange(256)
        b45 = b19 if rng.random() < 0.5 else rng.randrange(256)
        ebx, ecx, eax = rng.getrandbits(32), rng.choice([0, 0, rng.getrandbits(32)]), rng.getrandbits(32)
        slots = [rng.randrange(8) for _ in range(8)]
        offsets = [(STUBS + 0x20*s - TABLE) & 0xffffffff for s in slots]
        cpu.mem_write(CALLER, b'\xe8' + struct.pack('<i', BASE+0xc88c - (CALLER+5)))
        cpu.mem_write(TABLE, b''.join(struct.pack('<I', o) for o in offsets))
        cpu.mem_write(0x1c49, struct.pack('<I', PARTICIPANT))
        cpu.mem_write(PARTICIPANT+0x45, bytes([b45]))
        record = bytearray(rng.randbytes(0x40))
        record[0x0f], record[0x14], record[0x19] = b0f, b14, b19
        cpu.mem_write(RECORD, bytes(record))
        cpu.mem_write(SEEN, bytes(12))
        cpu.mem_write(0x50e, bytes(4))
        for reg, value in [(UC_X86_REG_EAX, eax), (UC_X86_REG_EBX, ebx), (UC_X86_REG_ECX, ecx),
                           (UC_X86_REG_EDX, 0x11111111), (UC_X86_REG_ESI, RECORD),
                           (UC_X86_REG_EDI, 0), (UC_X86_REG_EBP, 0), (UC_X86_REG_ESP, STACK)]:
            cpu.reg_write(reg, value)
        cpu.emu_start(CALLER, 0, count=200)
        ip = cpu.reg_read(UC_X86_REG_EIP)
        if ip not in stops or cpu.reg_read(UC_X86_REG_ESP) != STACK - 4:
            raise ValueError((i, hex(ip)))
        seen = struct.unpack('<III', cpu.mem_read(SEEN, 12))
        cases.append(dict(
            b0f=b0f, b14=b14, b19=b19, b45=b45, eax=eax, ebx=ebx, ecx=ecx, offsets=offsets,
            out=dict(exit=stops[ip], eax=cpu.reg_read(UC_X86_REG_EAX), ebx=cpu.reg_read(UC_X86_REG_EBX),
                     edx=cpu.reg_read(UC_X86_REG_EDX), edi=cpu.reg_read(UC_X86_REG_EDI),
                     ebp=cpu.reg_read(UC_X86_REG_EBP), b0f=cpu.mem_read(RECORD+0x0f, 1)[0],
                     handler=struct.unpack('<I', cpu.mem_read(0x50e, 4))[0],
                     ret=struct.unpack('<I', cpu.mem_read(STACK-4, 4))[0],
                     seen=list(seen))))
    exits = {c['out']['exit'] for c in cases}
    states = {c['b14'] & 7 for c in cases}
    if exits != {'C8C9', 'C8E0'} or states != set(range(8)):
        raise ValueError('Cases do not cover both exits and all states')
    return dict(source_sha256=EXE_SHA256, table=TABLE, record=RECORD, participant=PARTICIPANT, cases=cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), separators=(',', ':'))+'\n')
