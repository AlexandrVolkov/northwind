"""C51: short scenarios of the inventory window on the machine code of NORWIND.EXE (rule 26.11 (2)).

Every scenario opens the window with 5593 for a participant holding a generated inventory, then runs passes of the mission loop:
the poll (as OriginalDefeatInput.Poll), the callbacks E559, 486D (67C0 reads a small map: one object on one of the three planes under
the pointer, fogged or not, on a tile of class 0..3) and E08B. The drawing services and the item use 124FD are recorded stubs; DF2A,
DEE4, DF7E, 125CE, E03C, E571, E5AB, 124D8, 4938, 21A3D, 67C0, 55B5, 55E0 and 5679 run as they are. After every pass the state L3[0..13h], the queue 7F2h..[DCE], the cursor [1946]/[1965] and the calls are hashed;
tests/InventoryWindowChecks.cs replays the same inputs through OriginalInventoryWindow.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ECX as CX, UC_X86_REG_ESI as SI, UC_X86_REG_EDI as DI,
    UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FLAGS)
from analyze_executable import read_le_objects, INNER_MZ
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine

SCENARIOS, PASSES = 48, 40
POOL, OBJ, TABLE, ARMY, KIND, NEUTRAL = 0x40000, 0x40400, 0x48000, 2, 3, 7
TEMPLATE = TABLE+0xab*KIND
WIDTH, HEIGHT, FOG, PLANES, TILES, DESC = 64, 48, 0x50000, (0x52000, 0x56000, 0x5a000), 0x5e000, 0x62000
DRAW = (0x1e133, 0x1e153, 0x1df08, 0x1df3c, 0x1e098, 0x1e0de, 0x1df7b, 0x3eea, 0x3f32, 0x7069, 0x7012, 0x6cd6, 0x1d7af, 0xb3b6, 0x6d4a, 0x6def)
FLAGS40 = (0, 0x8000, 0x4, 0x10000, 0x18004, 0x20020)


def inventory(s):
    return bytes(((s*7+j*5) % 35+1) if (j*3+s) % 4 and j < 4+s % 17 else 0 for j in range(20))


def pass_input(s, p):
    """The inputs of pass p of scenario s (the same formulas as InventoryWindowChecks)."""
    x = (440, 452, 300, 470, 445, 20)[(p//5+s) % 6]
    y = (s*37+p*23) % 480
    buttons = 1 if p % 7 in (2, 3) else 2 if p == 37 and s % 3 == 0 else 0
    key = 1 if p == 33 and s % 4 == 0 else 0
    view = ((s*3) % 32, (s*2) % 24)
    obj = (p+s) % 3 != 0
    owner = (s+p) % 4
    flags = FLAGS40[(s+p) % 6]
    war = (s*29) & 0xff
    t = s+p
    # the object: its plane, the fog bit of the player over it, the tile class, the visibility bits +20, the health +19
    return x, y, buttons, key, view, obj, owner, flags, war, p % 4, t % 3, t % 7 == 0, t % 4, 1 << t % 3, 0 if t % 11 == 0 else 5


def generate(game):
    cpu = machine(game)
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    w, read, reg, setreg = cpu.mem_write, cpu.mem_read, cpu.reg_read, cpu.reg_write
    log = bytearray()
    state = {}

    def put(addr, *words):
        w(addr, struct.pack('<'+'I'*len(words), *words))

    def u32(addr):
        return struct.unpack('<I', read(addr, 4))[0]

    def run(entry):
        put(0x30000, STOP)
        setreg(SP, 0x30000)
        setreg(FLAGS, 2)
        cpu.emu_start(BASE+entry, STOP, count=200000)
        if reg(IP) != STOP:
            raise ValueError((hex(entry), hex(reg(IP))))

    def hook(uc, addr, size, _):
        a = addr-BASE
        if a == 0x674f:
            log.extend(struct.pack('<II', 0x674f, 0))
        elif a == 0x6c66:
            log.extend(struct.pack('<II', 0x6c66, (reg(AX) & 0xffff)//0x19))
        elif a == 0xa4a9:
            if reg(AX):
                log.extend(struct.pack('<II', 0xa4a9, reg(AX)))
        elif a == 0x124fd:
            log.extend(struct.pack('<IIII', 0x124fd, (reg(AX) & 0xffff) | (reg(CX) & 0xffff) << 16, 0x124fd, reg(DI)))

    def indirect(uc, addr, size, _):
        # The callbacks are LE:1 offsets (the code selector has its own base): call [eax*4+14h] (486D), [esi+4] (DEE4), [esi+0Ch] (E559).
        a = addr-BASE
        target = u32(reg(AX)*4+0x14) if a == 0x4930 else u32(reg(SI)+(4 if a == 0xdf1e else 0xc))
        if a == 0x4930 and target not in (0x55b5, 0x55e0, 0x5679):
            setreg(IP, addr+size)   # the other states (the play mode 4965, the orders) are the scene's
            return
        sp = reg(SP)-4
        put(sp, addr+size)
        setreg(SP, sp)
        setreg(IP, BASE+target)

    for a in (0x4930, 0xdf1e, 0xe561):
        cpu.hook_add(UC_HOOK_CODE, indirect, begin=BASE+a, end=BASE+a)
    for a in (0x674f, 0x6c66, 0xa4a9, 0x124fd, *DRAW):
        w(BASE+a, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, hook, begin=BASE+a, end=BASE+a)
    hashes = []
    for s in range(SCENARIOS):
        w(0, ds[:0x10000])
        put(0x6aa, POOL)
        put(0x6ca+0x56*ARMY+4, TABLE)
        put(0x18ce, *PLANES)
        put(0x18da, FOG)
        w(0x18de, bytes([WIDTH]))
        put(0x18ee, TILES)
        put(0x18fe, DESC)
        w(0x1ca8, b'\x05')
        for k in range(4):
            put(DESC+8*k, k, 0)
        put(0x1942, 0)
        owner = 2+s % 3   # DS:97A + F5h · owner: the records of 0 and 1 would lie inside the queue of LE:3 on this flat machine
        w(0x1972, bytes([owner]))
        w(0x1971, bytes([NEUTRAL]))
        part = 0x97a+0xf5*owner
        w(part+0xcd, inventory(s))
        put(0xdce, 0x7f2)
        w(0, bytes(0x14))              # a fresh cursor state and mouse, as the port starts them
        w(0x1932, bytes(0x1969-0x1932))
        w(0x1c89, b'\0')
        log.clear()
        run(0x5593)
        digest = hashlib.sha256(bytes(log))
        for p in range(PASSES):
            x, y, buttons, key, view, obj, objowner, flags, war, ticks, plane, fogged, tile, seen, health = pass_input(s, p)
            log.clear()
            size = (WIDTH*32, HEIGHT*32)
            cell = (view[1]+max(0, y-16)//32) % HEIGHT*WIDTH+(view[0]+max(0, x-16)//32) % WIDTH
            for k in PLANES:
                w(k, bytes(4*WIDTH*HEIGHT))
            w(FOG, bytes(WIDTH*HEIGHT))
            w(TILES, bytes(4*WIDTH*HEIGHT))
            if obj:
                put(PLANES[plane]+4*cell, OBJ-POOL)
            w(FOG+cell, bytes([(1 << owner) if fogged else 0]))
            w(TILES+4*cell, struct.pack('<H', tile))   # 67D3 reads the word [18EE] + 4 · cell
            w(OBJ, bytes(0x30))
            w(OBJ, bytes([ARMY]))
            w(OBJ+3, bytes([objowner]))
            w(OBJ+0xe, bytes([KIND]))
            w(OBJ+0x19, bytes([health]))
            w(OBJ+0x20, bytes([seen]))
            w(TEMPLATE, bytes(0xab))
            put(TEMPLATE+0x40, flags)
            put(part+0x12, war)
            put(0x1906, *view)
            put(0x190e, view[0]*32, view[1]*32)
            put(0x18e6, *size)
            # the poll (OriginalDefeatInput.Poll)
            previous = struct.unpack('<H', read(0x193a, 2))[0]
            changed = buttons & 0xffff != previous
            if changed:
                put(0x193a, buttons)
            w(0x194b, bytes([previous & 255 if changed else 0]))
            put(0x1932, x, y)
            put(0x194d, x, y)
            put(0x1955, min(view[0]*32+max(0, x-16), size[0]-1), min(view[1]*32+max(0, y-16), size[1]-1))
            hx, hy = struct.unpack('<HH', read(0x1965, 4))
            put(0x195d, max(0, min(x-hx, 608)), max(0, min(y-hy, 448)))
            w(0x1c35, struct.pack('<H', key))
            w(0x19e7, bytes([ticks]))
            put(0x1946, 0)
            put(0x1965, 0)
            run(0xe559)
            run(0x486d)
            run(0xe08b)
            end = u32(0xdce)
            digest.update(bytes(log))
            digest.update(read(0, 0x14)+read(0xdce, 4)+read(0x7f2, end-0x7f2)+read(0x1946, 4)+read(0x1965, 4))
        hashes.append(digest.hexdigest())
    return dict(source_sha256=EXE_SHA256, scenarios=SCENARIOS, passes=PASSES, hashes=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(generate(args.game), indent=1)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
