"""C99. Run the leader WRK death service with real item classes and DAT layers."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX
from leader_wrk import prepare
from point_order import relocate_tools
from verify_campaign_marks import BASE, run


def generate(game):
    cpu, wrk = prepare(game)
    shift, data = relocate_tools(cpu, game)
    w = cpu.mem_write
    dat = (game/'ARMY__00.DAT').read_bytes()
    size = struct.unpack_from('<H', dat)[0]
    layers = list(dat[2+119:2+size:171])
    w(0x6ce, struct.pack('<I', 0x60000))
    w(0x60000, dat[2:2+size])
    w(shift+0x4191, data[0x4191:0x4191+36*25])
    w(0x6c6, bytes([3]))
    w(0x1972, bytes([1]))
    w(0x1cb5, bytes([1, 0, 2, 255]))
    calls = bytearray()

    def observe(uc, *_):
        a, b, x, y = (uc.reg_read(reg) for reg in
                      (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX))
        calls.extend(struct.pack('<BHHII', 67, a & 65535, b & 65535, x, y))

    cpu.hook_add(UC_HOOK_CODE, observe, begin=BASE+0xa758, end=BASE+0xa758)
    digest = hashlib.sha256()
    cases = created = 0
    for owner, item, slot, success in itertools.product(range(3), range(36), (0, 19, 20), (0, 1)):
        # Return ZF=1 or ZF=0 from the allocator, leaving the caller's OR AL,FF intact.
        w(BASE+0xa758, b'\x31\xc0'+(b'\x40' if success else b'\x90')+b'\xc3')
        cpu.ctl_remove_cache(BASE+0xa758, BASE+0xa75c)
        calls.clear()
        w(0x40003, struct.pack('<BII', owner, 0x2345, 0x7ff))
        w(0x1cad, struct.pack('<I', 1))
        for p in range(3):
            w(0x1ccb+22*p, bytes([p]))
        inv = 0x97a+245*owner+0xcd
        inventory = bytearray(20)
        if slot == 20:
            inventory[:] = bytes((item+i) % 36 for i in range(20))
        else:
            inventory[slot] = item
        w(inv, bytes(inventory))
        run(cpu, wrk+0x116e-BASE, 0, 0, 0x40000)
        digest.update(cpu.mem_read(inv, 20))
        digest.update(calls)
        digest.update(cpu.mem_read(0x1ccb+22*owner, 1))
        created += len(calls)//13
        cases += 1
    return dict(cases=cases, requests=created, layers=layers, sha256=digest.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    print(json.dumps(generate(parser.parse_args().game), indent=2))
