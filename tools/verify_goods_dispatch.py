"""C70. Native 123D3 through all flagged WRK receivers, 1243A through 5593 and A4A9."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX, UC_X86_REG_EDI as DI,
    UC_X86_REG_ESI as SI, UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP, UC_X86_REG_EFLAGS as FLAGS)
from verify_campaign_marks import machine, BASE, STOP
from analyze_executable import read_le_objects, INNER_MZ


def generate(game):
    cpu = machine(game)
    w, reg, put = cpu.mem_write, cpu.reg_read, cpu.reg_write
    hashes = []
    def run(entry, ax):
        w(0x80000, struct.pack('<I', STOP))
        for r, v in [(AX, ax), (BX, 0), (SI, 0x21000), (DI, 0x20000), (SP, 0x80000)]:
            put(r, v)
        cpu.emu_start(BASE+entry, STOP, count=5000)
        if reg(IP) != STOP:
            raise ValueError((entry, ax, reg(IP)))
        digest.update(bytes([reg(AX)&255, reg(FLAGS)>>6&1]))

    def appearance(*_):
        log.extend(b'N'+struct.pack('<I', reg(AX)&255))

    w(0x4d, struct.pack('<I', 0x7000))
    w(0x7000, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, appearance, begin=0x7000, end=0x7000)
    w(0x109, struct.pack('<I', 0x7010))
    w(0x7010, b'\xb8\x4d\x00\x00\x00\xc3')
    receivers = []
    for army in range(5):
        dat = (game/f'ARMY__0{army}.DAT').read_bytes()
        w(0x30000, dat[2:])
        w(0x40000, (game/f'ARMY__0{army}.WRK').read_bytes())
        cpu.ctl_flush_tb()
        w(0x6ca+86*army+4, struct.pack('<IBI', 0x30000, 0, 0x40000))
        for kind in range(int.from_bytes(dat[:2],'little')//171):
            p = 2+kind*171
            flags = struct.unpack_from('<I', dat, p+64)[0]
            if not flags&0x20000 and kind:
                continue
            script = struct.unpack_from('<I', dat, p+59)[0]
            receivers.append([army, kind, script, flags&0x20000])
            digest = hashlib.sha256()
            for i in range(516):
                r = bytearray(80)
                r[0], r[14], r[20], r[37], r[49] = army, kind, 0x93, 17, (i>>8)&1
                r[25] = 1 if i < 512 else [0, 127, 128, 255][i-512]
                w(0x20000, bytes(r))
                w(0x19c3, bytes(4))
                log = bytearray()
                run(0x123d3, i&255)
                digest.update(cpu.mem_read(0x20000, 80)+cpu.mem_read(0x19c3, 4)+log)
            hashes.append(digest.hexdigest())

    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    w(0x4191, ds[0x4191:0x46da])
    for p in (0x4191+25*j+4 for j in [1, 2, 5, 24, 26]):
        w(p, struct.pack('<I', BASE+int.from_bytes(ds[p:p+4], 'little')))
    for p in (0x466e+4, 0x46b3+4):
        w(p, struct.pack('<I', BASE+int.from_bytes(ds[p:p+4], 'little')))
    # 1EAD8 returns the statistics block. The audio driver receives A4A9's registers.
    w(BASE+0x1ead8, b'\xba\x00\x00\x06\x00\xc3')
    w(BASE+0x1416b, b'\xc3')
    def sound(*_):
        log.extend(struct.pack('<II', reg(AX), reg(BX)))
    cpu.hook_add(UC_HOOK_CODE, sound, begin=BASE+0x1416b, end=BASE+0x1416b)
    inventory = []
    for item in (0, 1, 2, 5, 24, 26):
        digest = hashlib.sha256()
        for i in range(88):
            # Keep participant records clear of the widget queue in the flat Unicorn address space.
            owner = 6+i%2
            p = 0x97a+owner*245
            slots = bytearray([5]*20)
            if i//2%22 < 20:
                slots[i//2%22] = 0
            if i >= 44:
                slots[7] = 25
            w(p, bytes(245))
            w(p+0xcd, bytes(slots))
            w(0x61a08, bytes(8))
            w(0, bytes(20))
            w(0x1972, bytes([6]))
            w(0xdce, struct.pack('<I', 0x7f2))
            log = bytearray()
            run(0x1243a, owner*256+item)
            end = int.from_bytes(cpu.mem_read(0xdce, 4), 'little')
            digest.update(cpu.mem_read(p, 245)+cpu.mem_read(0x61a08, 8))
            digest.update(cpu.mem_read(0, 20)+cpu.mem_read(0x7f2, end-0x7f2)+log)
        inventory.append(digest.hexdigest())
    return dict(receivers=receivers, hashes=hashes, inventory=inventory)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n', encoding='utf-8')
