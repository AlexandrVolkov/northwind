"""C9. Replay the native menu loop from the game plaque to the orb."""
import argparse
from collections import defaultdict
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EDI, UC_X86_REG_ESI, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, machine, run
from analyze_executable import INNER_MZ, read_le_objects


def replay(game, shift):
    cpu = machine(game)
    ds = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
    records = bytearray(ds[0xadbc:0xaf6d])
    pos = 0
    while struct.unpack_from('<I', records, pos)[0] != 0xffffffff:
        for field in (6, 10):
            value = struct.unpack_from('<I', records, pos+field)[0]
            if value:
                struct.pack_into('<I', records, pos+field, value+BASE)
        pos += struct.unpack_from('<I', records, pos)[0]
    cpu.mem_write(0xadbc, bytes(records))
    frames = defaultdict(list)
    phases = []

    def draw(cpu, addr, size, data):
        frames[cpu.reg_read(UC_X86_REG_EDI)].append((tick, cpu.reg_read(UC_X86_REG_ESI)))

    # Graphics, audio mixer, input polling, file operations and save-slot widgets.
    for addr in (0x194b2, 0x1cc83, 0x1cca6, 0x14bb1, 0x1ba12, 0x19668, 0x195c4, 0x1b5ad,
                 0x186c6, 0x186f7, 0x3d67, 0x3df2, 0x3d40, 0x114e8, 0x1b588, 0x1b5d8, 0x1416b):
        cpu.mem_write(BASE+addr, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, draw, begin=BASE+0x186c6, end=BASE+0x186c6)
    run(cpu, 0x18c7f, 0, 0, 0)
    for tick in range(1000+shift):
        phase = cpu.mem_read(0xa0aa, 1)[0]
        if not phases or phases[-1][1] != phase:
            phases.append((tick, phase))
        cpu.mem_write(0x19e4, bytes([tick & 255]))
        x, y = (300, 155) if tick == 303+shift else (210, 60) if tick == 610+shift else (0, 0)
        cpu.mem_write(0x194d, struct.pack('<II', x, y))
        cpu.mem_write(0x194b, bytes([int(x != 0)]))
        cpu.emu_start(BASE+0x187b8, BASE+0x187fe, count=6000)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+0x187fe or cpu.reg_read(UC_X86_REG_ESP) != 0x80004:
            raise ValueError(f'Loop escaped on tick {tick}')
        if cpu.mem_read(0xa0a7, 1)[0] != 255:
            break
    if [phase for _, phase in phases] != [0, 1, 2, 3] or cpu.mem_read(0xa0a7, 1)[0] != 1:
        raise ValueError(f'Unexpected menu sequence with delay {shift}: {phases}')
    expected = {0xadbc: (254, 256), 0xaded: (257, 257), 0xae1e: (260, 260),
                0xae4f: (60, 89), 0xae7c: (122, 172), 0xaea9: (173, 202),
                0xaed6: (264, 266), 0xaf38: (205, 253)}
    if frames.keys() != expected.keys():
        raise ValueError('Unexpected widget set')
    if shift == 0:
        print(phases, tick)
        if phases != [(0, 0), (311, 1), (461, 2), (618, 3)] or tick != 862:
            raise ValueError('Unexpected timing')
    for address, samples in frames.items():
        values = {v for _, v in samples}
        lo, hi = expected[address]
        if address == 0xaf38:
            # The orb switches phase before the hourglass update in the same pass.
            first_tick = samples[0][0]
            elapsed = (first_tick-ds[address+0x13]) & 255
            lo = 204 if elapsed < 5 else 205
            if samples[0][1] != lo:
                raise ValueError(f'Initial hourglass frame differs for delay {shift}')
        if values != set(range(lo, hi+1)):
            raise ValueError(f'Unexpected frames at {address:X} with delay {shift}: {values}')
        if shift == 0:
            print(f'{address:X}', len(samples), min(values), max(values), len(values))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    game = parser.parse_args().game
    for shift in range(300):
        replay(game, shift)
    print('300 menu cycles verified')
