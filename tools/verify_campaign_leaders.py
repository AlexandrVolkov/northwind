"""C48: real HISTORY offsets through 1A60A -> 1A901 -> 186C6 -> 1E133 -> 19465."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, EXE_SHA256, STOP, machine

SPR = 0x20000
FRAME = 0x80000
MARK = 0x70000


def generate(game):
    cpu = machine(game)
    history = (game/'HISTORY.SPR').read_bytes()
    cpu.mem_write(SPR, history)
    cpu.mem_write(0x8000, struct.pack('<I', STOP))
    cpu.mem_write(0xb1bc, struct.pack('<II', MARK, MARK+0x100))
    cpu.mem_write(0xa09b, struct.pack('<I', SPR))
    cpu.mem_write(0x68e, struct.pack('<I', FRAME))
    cpu.mem_write(0x91ae, struct.pack('<480I', *(i*640 for i in range(480))))
    for target in (0x3eea, 0x1b2e5):
        cpu.mem_write(BASE+target, b'\xc3')

    def underflow(uc, *_):
        if uc.reg_read(UC_X86_REG_EAX) > 16:
            uc.emu_stop()

    for pos in (0x19498, 0x194a1):
        cpu.hook_add(UC_HOOK_CODE, underflow, begin=BASE+pos, end=BASE+pos)

    def run(start, eax, esi=0):
        cpu.reg_write(UC_X86_REG_EAX, eax)
        cpu.reg_write(UC_X86_REG_ESI, esi)
        cpu.reg_write(UC_X86_REG_ESP, 0x8000)
        cpu.emu_start(BASE+start, STOP, count=10000)
        return cpu.reg_read(UC_X86_REG_EIP)

    digest = hashlib.sha256()
    bad = {}
    for player in range(8):
        for army in range(8):
            portrait = (player*3+army)%32
            # Keep the input separate from the archive and frame.
            source = 0x78000
            record = bytearray(0x84)
            record[0] = army
            record[0x20:0x23] = bytes([32, 64, portrait])
            cpu.mem_write(source, bytes(record))
            cpu.mem_write(0x1972, bytes([player]))
            cpu.mem_write(MARK, bytes(512))
            if run(0x1a553, source) != STOP:
                raise ValueError('Flag')
            digest.update(cpu.mem_read(MARK+1+16, 4))
            cpu.mem_write(MARK, bytes(512))
            if run(0x1a60a, source) != STOP:
                raise ValueError('Leader')
            address = MARK+0x100 if army == player else MARK+1
            digest.update(cpu.mem_read(MARK, 1))
            digest.update(cpu.mem_read(address+8, 12))
            end = run(0x1a901, 2, address)
            if end not in (STOP, BASE+0x19498, BASE+0x194a1):
                raise ValueError(hex(end))
            digest.update(bytes([end == STOP]))
            if end != STOP:
                bad[army] = hex(cpu.reg_read(UC_X86_REG_EAX))
    return dict(source_sha256=EXE_SHA256, history_sha256=hashlib.sha256(history).hexdigest(),
                sha256=digest.hexdigest(), remaining_after_first_run=bad)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
