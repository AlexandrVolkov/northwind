"""C39: run the whole 3x3 summary pass with real region and relation loops."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, EXE_SHA256, SUMMARY, machine

REGIONS = 0x20000


def generate(game):
    cpu = machine(game)
    cpu.mem_write(0xafb8, struct.pack('<I', REGIONS))
    cpu.mem_write(0xb1c0, struct.pack('<I', SUMMARY))
    hashes = []
    for group in range(3):
        digest = hashlib.sha256()
        for i in range(300):
            n = [7, 16, i%17][group]
            player = i%max(1, n)
            regions = bytearray(12*0x841)
            for area in range(12):
                start = area*0x841
                regions[start] = 2+int((i+area)%5 != 0)
                for slot in range(n):
                    at = start+1+slot*0x84
                    regions[at] = slot
                    value = i*413+area*53+slot*17
                    regions[at+1:at+1+n] = bytes((value+j)%6 for j in range(n))
                    struct.pack_into('<I', regions, at+0x17, [0,1999,2000,2001,0xffffffff][value%5])
                    for k in range(22):
                        regions[at+0x5a+k] = (value+37*k)%256
            cpu.mem_write(REGIONS, bytes(regions))
            cpu.mem_write(0x1972, bytes([player]))
            cpu.mem_write(0xafc1, bytes([n]))
            cpu.mem_write(SUMMARY, b'\xaa'*34+bytes(34)+b'\xbb'*20)
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE+0x1a38b, BASE+0x1a3d7, count=100000)
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x1a3d7 or cpu.reg_read(UC_X86_REG_ESP) != 0x80000:
                raise ValueError((group, i))
            digest.update(cpu.mem_read(SUMMARY, 0x58))
        hashes.append(digest.hexdigest())
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
