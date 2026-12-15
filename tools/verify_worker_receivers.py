"""C71. Exercise 8F70 via D182, WRK AH=5 and FS:71 at three receiver types."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn.x86_const import UC_X86_REG_EBX as BX, UC_X86_REG_EFLAGS as FLAGS
from analyze_executable import analyze, read_le_objects, INNER_MZ
from verify_worker_approach import ApproachOracle, approach_record


class Receivers(ApproachOracle):
    def guard(self, cpu, address, size, user_data):
        if any(a <= address-self.WRK < b for a, b in [(0xfe, 0x1bb), (0x524, 0x5b3)]):
            return
        super().guard(cpu, address, size, user_data)


def generate(game):
    report, code = analyze(game)
    o = Receivers(code, report['fs_assignments'])
    o.mode = 'approach'
    w = o.cpu.mem_write
    w(o.DAT, (game/'ARMY__02.DAT').read_bytes())
    w(o.WRK, (game/'ARMY__02.WRK').read_bytes())
    w(0x6aa, struct.pack('<I', o.POOL))
    w(0x6ca+2*86+4, struct.pack('<IBI', o.DAT+2, 0, o.WRK))
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][1]['payload']
    w(0x19d7, ds[0x19d7:0x19e0])
    hashes = []
    for kind in (2, 4, 6):
        digest = hashlib.sha256()
        for i in range(2048):
            p = [144+32*(i%3), 240, 256, 224, i&8]
            raw = approach_record((i&0xf0)|(i&3), [0, 2, 0x22, 0x33][i>>2&3], i&63, p)
            raw[3] = i>>8&1
            o.setup(raw)
            target = bytearray(37)
            target[0], target[14], target[25] = 2, kind, 100
            struct.pack_into('<II', target, 4, 256, 224)
            w(o.POOL+0x100, bytes(target))
            own = o.DAT+2+11*171
            w(own+0x40, struct.pack('<I', [0x20300, 0x21000, 0x20100, 0x300][i>>9]))
            w(0x1c49, struct.pack('<I', own))
            w(0x18e6, struct.pack('<II', 4096, 4096))
            o.cpu.reg_write(BX, 0)
            o.move = o.stop = False
            o.start(o.CODE+0x8f70)
            status = o.cpu.reg_read(BX)&255 if o.cpu.reg_read(FLAGS)&64 else 3
            digest.update(o.read()+bytes(o.cpu.mem_read(o.POOL+0x100, 37))+bytes([status, o.move, o.stop]))
        hashes.append(digest.hexdigest())
    return hashes


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
