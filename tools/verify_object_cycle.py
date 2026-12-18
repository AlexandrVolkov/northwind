"""C74. Execute 42BB/42E7 including changes to +09 and +10 by the WRK callbacks."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP,
                               UC_X86_REG_EIP as IP)
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w, read, reg = cpu.mem_write, cpu.mem_read, cpu.reg_read
    def put(p, v):
        w(p, struct.pack('<I', v))
    put(0x6aa, 0x40000)
    def script(uc, address, *_):
        pos = reg(SI)-0x40000
        owner, local = divmod(pos, 512)
        digest.update(struct.pack('<IIIB', pos, address, int.from_bytes(read(0x1c49, 4),'little'), reg(AX)>>8&255))
        digest.update(read(0x273f, 2))
        w(0x40000+pos+25, bytes([(i+pos//64)&255]))
        if local == 64:
            part = 0x97a+245*owner
            if i%4 == 1:
                put(part+9, owner*512+384)
            elif i%4 == 2:
                put(part+9, pos)
                put(0x40000+pos+16, 0)
            elif i%4 == 3:
                put(0x40000+pos+16, 128)
    for army in range(3):
        table = 0x50000+1024*army
        wrk = 0x60000+1024*army
        put(0x6ca+86*army+4, table)
        put(0x6ca+86*army+9, wrk)
        for kind in range(4):
            address = wrk+32*kind
            w(table+171*kind+3, bytes([kind+1, army+1]))
            put(table+171*kind+59, 32*kind)
            w(address, b'\xc3')
            cpu.hook_add(UC_HOOK_CODE, script, begin=address, end=address)
    hashes = []
    for count in (1, 4, 16):
        digest = hashlib.sha256()
        for i in range(128):
            w(0x6c6, bytes([count]))
            w(0x1c4e, bytes([i%7 != 0, [1, 1, 1, 1, 2, 0][i%6]]))
            w(0x19ea, bytes([(i*7)&255]))
            w(16, bytes([255-i]))
            for owner in range(count):
                part = 0x97a+245*owner
                start = 512*owner+64
                put(part+14, start)
                put(part+9, start+64*((i+owner)%5))
                for j in range(5):
                    pos = start+j*64
                    record = bytearray(64)
                    record[0], record[14] = (owner+j)%3, (i+j)%4
                    record[23], record[24], record[25] = 255, (i+j)%4, (i*3+j)&255
                    struct.pack_into('<I', record, 16, 64)
                    put_target = start+(j+1)%5*64 if i%3 else 0
                    struct.pack_into('<I', record, 28, put_target)
                    w(0x40000+pos, bytes(record))
            put(0x80000, STOP)
            cpu.reg_write(SP, 0x80000)
            cpu.emu_start(BASE+(0x42e7 if i%5 == 0 else 0x42bb), STOP, count=10000)
            if reg(IP) != STOP:
                raise ValueError((count, i))
            digest.update(read(0x1c4f, 1)+read(0x19ea, 1)+read(16, 1))
            digest.update(read(0x40000, 512*count))
            for owner in range(count):
                digest.update(read(0x97a+245*owner+9, 4))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
