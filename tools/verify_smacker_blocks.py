"""C41: execute Smacker frame setup, Huffman reads and four block types to RET."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn.x86_const import (UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_ESP, UC_X86_REG_EIP)
from verify_campaign_marks import BASE, STOP, EXE_SHA256, machine
from analyze_executable import INNER_MZ, read_le_objects


def generate(game, *, original_runs=False):
    cpu = machine(game)
    data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    cpu.mem_write(0x169bf, bytes(cpu.mem_read(BASE+0x169bf, 0x17bdf-0x169bf)))
    cpu.mem_write(0x9b69, data[0x9b69:0x9f69])
    cpu.mem_write(0x8000, struct.pack('<I', STOP))

    def words(addr, *values):
        cpu.mem_write(addr, struct.pack(f'<{len(values)}I', *values))

    for tree in range(4):
        table = 0x20010+tree*0x4000
        node = 0xe000+tree*64
        lookup = [((node+j*12) << 8) | (2+tree) for j in range(4)]
        cpu.mem_write(table, struct.pack('<4I', *lookup)*(256 if tree == 3 else 1024))
        history = 0x31000+tree*12
        words(0x2d014+tree*16, tree+123, history, history+4, history+8)
    words(0x2d010, 0xffff)
    if original_runs:
        cpu.mem_write(0x9980, data[0x9980:0x9a80])
    hashes = {}
    for mode in range(7 if original_runs else 5):
        digest = hashlib.sha256()
        for i in range(64):
            cols, rows = i%5+1, i//5%4+1
            if mode >= 5:
                cols, rows = struct.unpack_from('<I', data, 0x9980+4*i)[0]+1, 1
            pitch = cols*4+i%7
            frame_size = max(512, 4*pitch+16)
            words(0x9b49, 0x40000, pitch, 3*pitch-4, 4*(pitch-cols), 3*pitch, cols, cols, rows)
            if not original_runs:
                words(0x9980, 1, 2, 3, 8)
            cpu.mem_write(0x40000, b'\xa5'*frame_size)
            cpu.mem_write(0x32000, bytes((j*73+i*41+mode*3)%256 for j in range(512)))
            for tree in range(4):
                for j in range(4):
                    kind = j if mode == 4 else (mode-3 if mode >= 5 else mode)
                    index = i if original_runs else j
                    high = (i*256+index*4+kind if tree == 3 else (i*997+tree*325+j*71)%65536)
                    leaf = high << 16
                    words(0x2e000+tree*64+j*12, 0x1ffff if i%2 else leaf,
                          leaf, leaf ^ 0x55000000)
            cpu.reg_write(UC_X86_REG_ESP, 0x8000)
            cpu.reg_write(UC_X86_REG_EDI, 0x20000)
            cpu.reg_write(UC_X86_REG_ESI, 0x32000)
            cpu.emu_start(0x169bf, STOP, count=100000)
            if cpu.reg_read(UC_X86_REG_EIP) != STOP or cpu.reg_read(UC_X86_REG_ESP) != 0x8004:
                raise ValueError((mode, i))
            if original_runs:
                digest.update(cpu.mem_read(0x9980, 256))
                digest.update(cpu.mem_read(0x9b1e, 4))
            for addr, size in [(0x40000, frame_size), (0x31000, 48), (0x9abe, 100), (0x9b32, 4),
                               (0x9b3e, 3), (0x9b61, 8), (0x9f69, 12)]:
                digest.update(cpu.mem_read(addr, size))
        hashes[str(mode)] = digest.hexdigest()
    return dict(source_sha256=EXE_SHA256, hashes=hashes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    parser.add_argument('--original-runs', action='store_true')
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game, original_runs=args.original_runs), indent=2)+'\n')
