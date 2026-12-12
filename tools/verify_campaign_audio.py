"""C37. Check menu and campaign audio call sites and the original mixer requests."""
import argparse
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_ESI)
from music_source import generate
from verify_campaign_marks import BASE, machine, run

ROOT = Path(__file__).resolve().parents[1]


def calls(code, target):
    return [p for p in range(len(code)-4) if code[p] == 0xe8 and
            p+5+struct.unpack_from('<i', code, p+1)[0] == target]


def check(game):
    cpu = machine(game)
    data = generate(game)
    saved = json.loads((ROOT / 'data/original_audio_scenes.json').read_text())
    for key in ('menu_profiles', 'ambient_channels', 'banks', 'videos'):
        if data[key] != saved[key]:
            raise ValueError(f'Audio source has changed: {key}')

    code = cpu.mem_read(BASE, 0x23dc2)
    expected = {
        0x1cbf7: sorted(row['source_call'] for row in data['menu_profiles']),
        0x1cc1b: [0x19231, 0x19430],
        0x1cc32: [0x19284, 0x193f4, 0x1c7f8, 0x1c90d, 0x1c937, 0x1c94c, 0x1c9f7, 0x1ca44],
        0x1416b: [0xa43c, 0xa4a1, 0xa4ba, 0xa4d7] + [
            row['source_call'] for row in data['ambient_channels']] + [0x1cc14, 0x1cc47],
        0x14201: [0x327d, 0x3296, 0x32c0, 0x32e5, 0x1385a, 0x15f98, 0x16014,
                  0x18c68, 0x19cc7, 0x1a0a4, 0x1cfc0],
    }
    for target, sites in expected.items():
        actual = calls(code, target)
        if actual != sites:
            raise ValueError(f'Unexpected E8 calls to {target:X}: {actual}')
        print(f'{target:X}', *(f'{p:X}' for p in sites))

    mixer = BASE+0x1416b
    log = []

    def play(cpu, address, size, user):
        log.append(tuple(cpu.reg_read(reg) for reg in (UC_X86_REG_EAX, UC_X86_REG_EBX,
                         UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI)))

    cpu.mem_write(mixer, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, play, begin=mixer, end=mixer)
    for i in range(300):
        bank = 0x50000+i*32
        cpu.mem_write(0xa0a3, struct.pack('<I', bank))
        current = (0xffffffff, 0, 3, 4, 5)[i % 5]
        cpu.mem_write(0x9fc9, struct.pack('<I', current))
        sound = (0, 3, 4, 5)[i % 4]
        for entry in (0x1cbf7, 0x1cbf7, 0x1cc1b, 0x1cc32):
            log.clear()
            run(cpu, entry, sound, i, i*3)
            want = []
            if entry == 0x1cbf7 and current != sound:
                want = [(sound, 1, 0, 0, bank)]
                current = sound
            elif entry == 0x1cc32:
                want = [(1, 0x101, 0, 0, bank)]
            if log != want or cpu.mem_read(0x9fc9, 4) != struct.pack('<I', current):
                raise ValueError(f'Mixer mismatch in case {i}, {entry:X}: {log}')
    print('300 sequences, 1200 original calls matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    check(parser.parse_args().game)
