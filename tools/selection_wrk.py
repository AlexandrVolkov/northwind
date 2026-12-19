"""C98. Run selection callbacks with the six original DAT and WRK pairs."""
import argparse
from collections import Counter
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from analyze_executable import INNER_MZ, read_le_objects
from le3_references import references
from verify_campaign_marks import BASE, machine, run

# Loader instructions for the six services used by these callbacks.
SERVICES = {0x2967: (0x5d, 0xb394), 0x2a7f: (0xcd, 0xbe9d),
            0x2a89: (0xd1, 0xbea7), 0x2a9d: (0xd9, 0xbed7),
            0x2b29: (0x111, 0xbebb), 0x2cc3: (0x1bb, 0xbf07)}
OBJ = 0x40000


def prepare(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    for target, sites in references(raw, le, objects).items():
        for site in sites:
            put(BASE+site, shift+target)
    data = objects[2]['payload']
    w(shift, data)
    for address in (0x4e, 0x147, 0x216):
        put(shift+address+4, BASE+struct.unpack_from('<I', data, address+4)[0])
    put(shift+20, BASE+struct.unpack_from('<I', data, 20)[0])
    for site, (slot, target) in SERVICES.items():
        expected = struct.pack('<4sHI', bytes.fromhex('6467c706'), slot, target)
        if cpu.mem_read(BASE+site, 10) != expected:
            raise ValueError(f'Unexpected service at {site:X}')
        put(BASE+site+6, BASE+target)
        cpu.emu_start(BASE+site, BASE+site+10, count=1)
        if cpu.mem_read(slot, 4) != struct.pack('<I', BASE+target):
            raise ValueError(f'FS assignment {slot:X}')
    put(0x19ee, 0x60000)
    put(0x68e, 0x180000)
    put(0x64c, 0x70000)
    put(0x1922, 0x1d0000)
    cpu.mem_map(0x180000, 0x60000)
    w(0x60000, (game/'FONT_01.FNT').read_bytes())
    templates = []
    for army in range(6):
        wrk = 0x90000+army*0x5000
        dat = 0x50000+army*0x2000
        source = (game/f'ARMY__{army:02}.WRK').read_bytes()
        table = (game/f'ARMY__{army:02}.DAT').read_bytes()
        size = struct.unpack_from('<H', table)[0]
        if size % 171 or size > 0x2000 or size+2 > len(table) or len(source) > 0x5000:
            raise ValueError('Unexpected army layout')
        w(wrk, source)
        w(dat, table[2:2+size])
        put(0x6ce+86*army, dat)
        put(0x6d3+86*army, wrk)
        for kind in range(size//171):
            offset = struct.unpack_from('<I', table, 2+171*kind+0x3b)[0]
            if offset >= len(source):
                raise ValueError('Invalid selection callback')
            templates.append((army, kind, wrk+offset))
    return cpu, shift, templates


def check(game):
    cpu, shift, templates = prepare(game)
    hits = []
    entries = []
    for slot, target in SERVICES.values():
        cpu.hook_add(UC_HOOK_CODE, lambda u, a, n, tag: hits.append(tag),
                     slot, begin=BASE+target, end=BASE+target)
    cpu.hook_add(UC_HOOK_CODE, lambda u, a, *_: entries.append(a), begin=0x90000, end=0xadfff)
    cpu.mem_write(0x1969, struct.pack('<I', OBJ))
    counts = Counter()
    for army, kind, entry in templates:
        cpu.mem_write(OBJ, bytes([army])+bytes(13)+bytes([kind])+bytes(49))
        cpu.mem_write(shift+0xdce, struct.pack('<I', shift+0x7f2))
        hits.clear()
        entries.clear()
        run(cpu, 0xd182, 512, 0, OBJ)
        if not entries or entries[0] != entry:
            raise ValueError(f'Wrong WRK entry {army}/{kind}')
        counts[tuple(hits)] += 1
    return counts


def repeated(game, frame=False):
    from unicorn.x86_const import (UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                                   UC_X86_REG_EIP, UC_X86_REG_ESP)
    from verify_campaign_marks import STOP
    cpu, shift, templates = prepare(game)
    w = cpu.mem_write

    def put(at, *values):
        w(at, struct.pack(f'<{len(values)}I', *values))

    def execute(entry):
        put(0x80000, STOP)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+entry, STOP, count=200000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(f'Unexpected return {army}/{kind} at {cpu.reg_read(UC_X86_REG_EIP):X}')

    if frame:
        from music_source import checked_fixup
        raw = (game/'NORWIND.EXE').read_bytes()
        le, _ = read_le_objects(raw, INNER_MZ)
        checked_fixup(raw, le, 0x651b, 1, 0x6562)
        widgets = Counter()
        for pc in (0xe559, 0xe561, 0x5af6, 0x5b55, 0x6562):
            cpu.hook_add(UC_HOOK_CODE, lambda u, a, *_: widgets.update([a-BASE]),
                         begin=BASE+pc, end=BASE+pc)
        for row in (0x57, 0x75, 0x93, 0xb1, 0xcf, 0xed, 0x10b, 0x129, 0x150, 0x16e,
                    0x1f8, 0x21f, 0x23d, 0x25b, 0x279):
            callback = struct.unpack('<I', cpu.mem_read(shift+row+12, 4))[0]
            put(shift+row+12, BASE+callback)
        put(BASE+0x651b, BASE+0x6562)
        put(0x6ba, 0x74000)
    w(BASE+0xa4a9, b'\xc3')
    events = []
    for pc in (0x6a73, 0x6acd, 0xb616, 0x200b5, 0xd182, 0xa4a9):
        cpu.hook_add(UC_HOOK_CODE, lambda u, a, *_: events.append(a-BASE), begin=BASE+pc, end=BASE+pc)
    put(0x6aa, OBJ)
    put(0x18ce, 0x30000, 0x30400, 0x30800, 0x32000, 16, 16, 512, 512)
    put(0x18ee, 0x33000)
    put(0x18fe, 0x34000)
    put(shift+0xed20, 0x74000)
    put(0x983, 192)
    put(0x988, 64)
    put(0x30000+4*67, 64, 128)
    counts = Counter()
    for army, kind, entry in templates:
        flags = struct.unpack('<I', cpu.mem_read(0x50040+army*0x2000+kind*171, 4))[0]
        selectable = (flags & 0x8004) == 0
        for gap in (0, 2, 16):
            w(shift, bytes(20))
            put(0x193a, 0)
            put(0x1969, 0)
            put(shift+0xdce, shift+0x7f2)
            w(0x1c86, bytes(4))
            for obj in (OBJ+64, OBJ+128):
                w(obj, bytes([army])+bytes(13)+bytes([kind, 1])+bytes(48))
                put(obj+16, 64)
                w(obj+25, b'\x40')
            events.clear()
            for tick, button in enumerate([1, 0]+[0]*gap+[1, 0]):
                w(0x19e4, bytes([tick]))
                for reg, value in [(UC_X86_REG_EBX, button), (UC_X86_REG_ECX, 122), (UC_X86_REG_EDX, 154)]:
                    cpu.reg_write(reg, value)
                execute(0x11538)
                execute(0x4543 if frame else 0x486d)
                expected = OBJ+64 if selectable and tick else 0
                if cpu.mem_read(0x1969, 4) != struct.pack('<I', expected):
                    raise ValueError(f'Unexpected selection {army}/{kind} at tick {tick}')
            if events != [0x6a73, 0xd182, 0xa4a9]*(2 if selectable else 0):
                raise ValueError(f'Unexpected calls {army}/{kind}')
            if any(cpu.mem_read(OBJ+64, 128)[27::64]) or cpu.mem_read(0x749df, 1)[0]:
                raise ValueError('Unexpected selection group')
            if selectable and cpu.mem_read(0x19c3, 4) != struct.pack('<I', entry):
                raise ValueError('Wrong selection callback')
            counts[tuple(events)] += 1
    return (counts, widgets) if frame else counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    game = parser.parse_args().game
    print(check(game))
    print(repeated(game))
    print(repeated(game, frame=True))
