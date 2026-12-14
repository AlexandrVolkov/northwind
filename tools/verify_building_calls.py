"""C56. List direct FS calls and run the castle registration branch on original OBE chains."""
import argparse
from collections import Counter
from pathlib import Path
import re
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_ESI, UC_X86_REG_EIP,
                              UC_X86_REG_EDI, UC_X86_REG_ECX, UC_X86_REG_EDX)
from campaign_roles import MAPS, export_map
from import_game import decode_objects, decode_scenario
from verify_campaign_marks import BASE, machine


def sites(game):
    for army in range(6):
        wrk = (game/f'ARMY__{army:02}.WRK').read_bytes()
        for slot in (0x19, 0x1d, 0x19f):
            call = bytes.fromhex('64 67 ff 16')+struct.pack('<H', slot)
            addresses = [m.start() for m in re.finditer(re.escape(call), wrk)]
            if slot == 0x19f and addresses != ([0x16d] if army == 2 else []):
                raise ValueError(('FS:19F', army, addresses))
            if slot == 0x1d and len(addresses) != [0, 22, 29, 23, 0, 4][army]:
                raise ValueError(('FS:1D', army, addresses))
            if addresses:
                print(f'{army:02} FS:{slot:X}', ' '.join(f'{p:X}' for p in addresses))


def registrations(game):
    # Run each visible path up to the registration, never emulate the remainder of the unit step.
    for army in (1, 2, 3, 5):
        dat = (game/f'ARMY__{army:02}.DAT').read_bytes()
        wrk = (game/f'ARMY__{army:02}.WRK').read_bytes()
        cpu = machine(game)
        base, obj, stop = 0x20000, 0x50000, 0x60000
        w = cpu.mem_write
        w(base, wrk)
        # Return and unprovided services end the probe at address zero.
        cpu.hook_add(UC_HOOK_CODE, lambda uc, *args: uc.emu_stop(), begin=0, end=1)
        # 2B74 reads participant and statistics via 6D/1B7 before jumping to 7F0.
        # Zero-filled structures are supplied through ECX and EDX.
        w(0x1d, struct.pack('<I', stop))
        for slot in (0x6d, 0x1b7):
            w(slot, struct.pack('<I', stop+1))
        w(stop+1, b'\xc3')
        hits = {}
        expected = {m.start() for m in re.finditer(bytes.fromhex('64 67 ff 16 1d 00'), wrk)}
        for i in range(int.from_bytes(dat[:2], 'little')//171):
            entry = struct.unpack_from('<I', dat, 2+171*i+59)[0]
            requires_health = (army, entry) in {(1, 0x7a0), (2, 0xd85)} or (
                army == 3 and entry in {0xe4, 0x2b63, 0x71a, 0x7ce, 0x7df, 0x2710,
                                        0x2780, 0x278d, 0x2a6b, 0x2c6d})
            cases = [(0, 0, 80), (1, 0x81, 80), (1, 1, 80)]
            if requires_health:
                cases.extend([(1, 0x81, 0), (1, 0x81, 255)])
            for ah, state, health in cases:
                w(obj, bytes(128))
                w(obj+0x14, bytes([state]))
                w(obj+0x19, bytes([health]))
                cpu.reg_write(UC_X86_REG_EAX, ah << 8)
                cpu.reg_write(UC_X86_REG_ESI, obj)
                cpu.reg_write(UC_X86_REG_EDI, obj)
                cpu.reg_write(UC_X86_REG_ECX, obj+0x100)
                cpu.reg_write(UC_X86_REG_EDX, obj+0x200)
                cpu.reg_write(UC_X86_REG_ESP, 0x90000)
                w(0x90000, bytes(4))
                cpu.emu_start(base+entry, stop, count=80)
                if cpu.reg_read(UC_X86_REG_EIP) == stop:
                    p = int.from_bytes(cpu.mem_read(cpu.reg_read(UC_X86_REG_ESP), 4), 'little')-base-6
                    if state == 1 or health != 80:
                        raise ValueError(('unexpected repeat', army, i, p))
                    if ah and cpu.mem_read(obj+0x14, 1)[0] & 0x80:
                        raise ValueError(('registration flag remains set', army, i, p))
                    hits.setdefault(p, []).append((i, ah, entry))
                    if army == 3 and entry == 0x3f8:
                        cpu.emu_start(base+0x439, stop, count=3)
                        if cpu.reg_read(UC_X86_REG_EIP) != stop or cpu.mem_read(obj+13, 1)[0] != 1:
                            raise ValueError('missing second layer')
                        second = int.from_bytes(cpu.mem_read(cpu.reg_read(UC_X86_REG_ESP), 4), 'little')-base-6
                        hits[second] = [(i, ah, entry)]
        if hits.keys() != expected:
            raise ValueError((army, hits.keys() ^ expected))
        for addr, records in sorted(hits.items()):
            print(f'{army:02} {addr:X}', ', '.join(f'T{i}/{entry:X} AH={ah}' for i, ah, entry in records))


def castles(game):
    cpu = machine(game)
    wrk, pool = 0x20000, 0x30000
    w = cpu.mem_write
    w(wrk, (game/'ARMY__02.WRK').read_bytes())

    def put(p, v):
        w(p, struct.pack('<I', v))

    def log(uc, address, size, data):
        if address == BASE+0xd1ba:
            calls.append((uc.reg_read(UC_X86_REG_ESI)-pool, uc.reg_read(UC_X86_REG_EAX)&255))
        else:
            services.append(address)

    for addr in (BASE+0xd1ba, 0x7000, 0x7001, BASE+0xb319):
        cpu.hook_add(UC_HOOK_CODE, log, begin=addr, end=addr)
    w(BASE+0xd1ba, b'\xc3')
    w(0x7000, b'\xc3\xc3')
    put(0x1d, 0x7000)
    put(0x85, 0x7001)
    put(0x19f, BASE+0xb319)
    put(0x6aa, pool)
    observed = {}
    for n in MAPS:
        scn = decode_scenario((game/f'SCENA_{n:02}.SCN').read_bytes())
        players = export_map(n, game)['participants']
        if players[-1]['character'] != 6 or players[-1]['army'] != 4:
            raise ValueError(('last participant', n))
        w(0x6c6, bytes([len(players)]))
        for i, name in enumerate(scn['army_files']):
            base = 0x50000+i*0x4000
            put(0x6ce+86*i, base)
            w(base, (game/name).read_bytes()[2:])
        for player in players:
            slot = player['slot']
            raw = (game/f'MAP_{n:_<2}{slot+1:02}.OBE').read_bytes()
            records = {o['file_offset']: bytes.fromhex(o['raw_record_hex']) for o in decode_objects(raw)}
            for offset, r in records.items():
                if scn['army_files'][r[0]] != 'ARMY__02.DAT' or r[14] != 2:
                    continue
                if r[3] != slot or len(raw) > 65536:
                    raise ValueError((n, slot))
                w(pool, raw)
                put(0x97a+245*slot+14, 0)
                put(0x97a+245*slot+9, len(raw))
                for step in range(2):
                    calls, services = [], []
                    cpu.reg_write(UC_X86_REG_ESI, pool+offset)
                    cpu.reg_write(UC_X86_REG_EAX, 0x100)
                    cpu.reg_write(UC_X86_REG_ESP, 0x90000)
                    cpu.emu_start(wrk+0xfe, wrk+0x173, count=100000)
                    if cpu.reg_read(UC_X86_REG_EIP) != wrk+0x173:
                        raise ValueError('castle did not reach FS:121')
                    if services != ([0x7000, 0x7001, BASE+0xb319] if step == 0 and r[20]&128 else []):
                        raise ValueError((n, slot, services))
                    if any(owner != len(players)-1 for _, owner in calls) or (step and calls):
                        raise ValueError(calls)
                    if step == 0:
                        kinds = Counter((records[p][0], records[p][14]) for p, _ in calls)
                        observed[n, slot] = dict(kinds)
                        print(n, slot, hex(r[20]), players[-1]['character'], len(calls), dict(kinds))
    expected = {(3, 3): {(2, 9): 3}, (6, 3): {(2, 9): 3}, (8, 3): {(2, 9): 3, (2, 5): 22}}
    if len(observed) != 18 or {k: v for k, v in observed.items() if v} != expected:
        raise ValueError(observed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    game = parser.parse_args().game
    sites(game)
    registrations(game)
    castles(game)
