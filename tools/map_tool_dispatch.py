"""C98. Execute all 14 tools from 486D outside the main viewport."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_ESI
from analyze_executable import INNER_MZ, read_le_objects
from le3_references import references
from verify_campaign_marks import BASE, machine, run


def generate(game):
    cpu = machine(game)
    raw = (game/'NORWIND.EXE').read_bytes()
    le, objects = read_le_objects(raw, INNER_MZ)
    shift = objects[2]['preferred_base']-objects[1]['preferred_base']
    w = cpu.mem_write

    def put(at, value):
        w(at, struct.pack('<I', value))

    for target, sites in references(raw, le, objects).items():
        for site in sites:
            if 0x486d <= site < 0x5716 or 0xdee4 <= site < 0xdf2a or 0x124d8 <= site < 0x124fd:
                put(BASE+site, shift+target)
    data = objects[2]['payload']
    handlers = struct.unpack_from('<14I', data, 20)
    for i, handler in enumerate(handlers):
        put(shift+20+4*i, BASE+handler)
    w(shift+0x1d1, data[0x1d1:0x206])
    put(shift+0xdce, shift+0xdce)  # full widget queue, DEE4 exits without initialization
    put(0x194d, 510)
    put(0x1951, 120)
    w(0x1972, b'\x03')
    w(shift+0x4190, b'\x25')
    widgets = []

    def observe(uc, address, size, user):
        widgets.append(uc.reg_read(UC_X86_REG_ESI)-shift)

    cpu.hook_add(UC_HOOK_CODE, observe, begin=BASE+0xdee4, end=BASE+0xdee4)
    digest = hashlib.sha256()
    count = 0
    for tool in range(14):
        for key in (0, 1, 0x101):
            for previous in range(4):
                for grouped in range(2):
                    for item in (0, 19, 20):
                        w(shift+2, bytes([tool, 3, 0])+b'\xa5'*4)
                        w(shift+18, bytes([tool]))
                        w(0x1c35, struct.pack('<H', key))
                        w(0x194b, bytes([previous]))
                        w(0x1c89, bytes([grouped]))
                        w(0x19c2, b'\x00')
                        w(0x1a1b, b'\x42')
                        inventory = 0x97a+245*3+0xcd
                        w(inventory, bytes(21))
                        w(inventory+item, b'\x25')
                        run(cpu, 0x486d, 0, 0, 0)
                        result = (cpu.mem_read(shift+2, 7)+cpu.mem_read(shift+18, 1)
                                  +cpu.mem_read(0x19c2, 1)+cpu.mem_read(0x1a1b, 1))
                        digest.update(result)
                        count += 1
    if widgets != [0x1d1]*48:
        raise ValueError('Unexpected widget dispatch')
    return dict(cases=count, sha256=digest.hexdigest(), handlers=list(handlers))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
