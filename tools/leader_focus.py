"""C98. 4965 Space key through A320, selection and panel reset."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX
from analyze_executable import INNER_MZ, read_le_objects
from verify_campaign_marks import BASE, machine, run


def generate(game):
    cpu = machine(game)
    w = cpu.mem_write

    def put(at, *values):
        w(at, struct.pack(f'<{len(values)}I', *values))

    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    for address in (0x4e, 0x147):
        size, callback = struct.unpack_from('<II', data, address)
        w(address, data[address:address+9+size])
        put(address+4, BASE+callback)
        w(BASE+callback, b'\xc3')
    for entry in (0x1df08, 0xd182, 0xa4a9):
        w(BASE+entry, b'\xc3')
    sounds = []

    def sound(uc, address, size, user):
        sounds.append(uc.reg_read(UC_X86_REG_EAX))

    cpu.hook_add(UC_HOOK_CODE, sound, begin=BASE+0xa4a9, end=BASE+0xa4a9)
    put(0x18de, 64, 48)
    digest = hashlib.sha256()
    count = 0
    for widget in (0, 0x28, 0x2a, 0x128):
        for key in (0x39, 0x139):
            for leader, selected in ((0, 0x40100), (0x40000, 0x40000), (0x40000, 0x40100)):
                for x in (0, 223, 224, 351, 1824, 2047):
                    for y in (0, 223, 224, 415, 1312, 1535):
                        put(0, widget)
                        put(5, 0)
                        put(0x1c35, key)
                        put(0x1974, leader)
                        put(0x1969, selected)
                        put(0x40004, x, y)
                        put(0x1906, 3, 5, 96, 160)
                        w(0x33b, b'\xa5'*786)
                        w(0x1c89, b'\x01')
                        w(0x1a1b, b'\x00')
                        w(0x1978, b'\xaa'*72)
                        put(0xdce, 0x7f2)
                        sounds.clear()
                        run(cpu, 0x4965, 0, 0, 0)
                        for at, size in [(0, 2), (0x1969, 4), (0x1906, 16), (0x33b, 786),
                                         (0x1c89, 1), (0x1a1b, 1), (0x1978, 72), (0xdce, 4)]:
                            digest.update(cpu.mem_read(at, size))
                        digest.update(bytes([len(sounds), *sounds]))
                        count += 1
    return dict(cases=count, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
