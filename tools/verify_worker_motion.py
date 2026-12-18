"""C71. Run entire swings from 9210 via 93AD, 945C and 9727 into WRK 6FE / 735."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP,
                               UC_X86_REG_EIP as IP)
from forestry_source import source_constants
from verify_campaign_marks import machine, BASE, STOP


def generate(game):
    cpu = machine(game)
    w, reg = cpu.mem_write, cpu.reg_read
    def put(p, v):
        w(p, struct.pack('<I', v))
    dat = (game/'ARMY__00.DAT').read_bytes()
    w(0x40000, (game/'ARMY__00.WRK').read_bytes())
    w(0x50000, dat[2+int.from_bytes(dat[:2], 'little'):])
    put(0x6ca+9, 0x40000)
    put(0x6ca+13, 0x50000)
    put(0x6aa, 0x20000)
    put(0x6b2, 0x60000)
    put(0x18e6, 512)
    put(0x18ea, 512)
    put(0x1c49, 0x30000)
    put(0x109, BASE+0x9e41)
    w(0x297e, bytes(source_constants(game)['random_values']))
    put(0x18de, 16)
    put(0x18ee, 0x70000)
    put(0x18fe, 0x72000)
    hashes = []
    for obj in (False, True):
        digest = hashlib.sha256()
        for i in range(128):
            put(0x19c3, 0)
            put(0x19e0, 0x60000)
            w(0x60000, bytes([255])*34)
            r = bytearray(80)
            r[0], r[3], r[0x25], r[0x2d], r[0x2f] = 2, 1, i, 0x30, 23
            r[25] = r[26] = 25
            w(0x19ea, bytes([i%2, i, 2*i]))
            r[0x22], r[0x23] = (255 if obj else i), 7
            r[0x1c] = 128
            struct.pack_into('<II', r, 4, i*4, 240)
            w(0x20000, bytes(r))
            w(0x20084, struct.pack('<IIBB', 500+i, 300-i, 0, 128+i))
            t = bytearray(171)
            t[0x45], t[0x58] = 25, 1
            t[0x48:0x4f] = bytes([250, 1, 3, 5, 2, 1, 2])
            t[0x60:0x70] = bytes(range(246, 256))+bytes(range(6))
            t[0x70] = 132+i%2
            w(0x30000, bytes(t))
            for step in range(8):
                put(0x80000, STOP)
                cpu.reg_write(SI, 0x20000)
                cpu.reg_write(SP, 0x80000)
                cpu.emu_start(BASE+0x90e9, STOP, count=500)
                if reg(IP) != STOP:
                    raise ValueError((obj, i, step))
                digest.update(cpu.mem_read(0x20000, 80)+cpu.mem_read(0x60000, 34))
                digest.update(cpu.mem_read(0x19eb, 2))
                digest.update(cpu.mem_read(0x19c3, 4)+cpu.mem_read(0x19e0, 4)+bytes([reg(AX)&255]))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
