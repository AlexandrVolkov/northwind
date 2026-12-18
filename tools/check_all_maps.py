"""C88. Reimport all original maps and trace the three DOS segment reads."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ECX as CX,
                              UC_X86_REG_EDX as DX, UC_X86_REG_EIP as IP)
from import_game import audit_directory, import_directory
from verify_campaign_marks import BASE, machine

ROOT = Path(__file__).resolve().parents[1]


def check_reads(cpu, count):
    trace = []

    def interrupt(uc, number, _):
        fn = uc.reg_read(AX) >> 8 & 255
        if number != 0x21 or fn not in (0x3f, 0x3e):
            raise ValueError('Unexpected DOS service')
        if fn == 0x3f:
            trace.append((uc.reg_read(DX), uc.reg_read(CX)))
            uc.reg_write(AX, uc.reg_read(CX))
        else:
            trace.append('close')

    hook = cpu.hook_add(UC_HOOK_INTR, interrupt)
    try:
        cpu.mem_write(0x696, struct.pack('<I', 0x30000))
        cpu.mem_write(0x30004, struct.pack('<I', count))
        cpu.reg_write(DX, 0x40000)
        cpu.emu_start(BASE+0x38ab, BASE+0x38e5, count=40)
    finally:
        cpu.hook_del(hook)
    expected = [(0x40000, count), (0x40000+count, 8*count), (0x40000+9*count, 1024*count), 'close']
    if cpu.reg_read(IP) != BASE+0x38e5 or trace != expected:
        raise ValueError(trace)
    return 21+sum(length for _, length in trace[:3])


def tail_info(raw, start, tiles):
    tail = raw[start:]
    if len(tail) != 16384:
        raise ValueError('Unexpected SEG trailer size')
    words = struct.unpack('<4096I', tail)
    unusual = [i for i, v in enumerate(words) if v != 0xffffffff and v >= tiles]
    return dict(offset=start, length=len(tail), outside_tile_range=unusual,
                sha256=hashlib.sha256(tail).hexdigest())


def run(game):
    cpu = machine(game)
    work = ROOT/'build'
    work.mkdir(exist_ok=True)
    results = {}
    with tempfile.TemporaryDirectory(dir=work, prefix='c88-') as tmp:
        for scn in audit_directory(game)['scenarios']:
            number = int(scn['file'][6:8])
            destination = Path(tmp)/str(number)
            import_directory(game, destination, number)
            files = {}
            for item in sorted(destination.iterdir()):
                if number == 1:
                    subprocess.run(['cmp', item, ROOT/'assets/imported'/item.name], check=True)
                files[item.name] = hashlib.sha256(item.read_bytes()).hexdigest()
            tiles = scn['tile_count']
            start = check_reads(cpu, tiles)
            tail = tail_info((game/scn['segment_file']).read_bytes(), start, tiles)
            results[str(number)] = dict(scenario=scn['file'], segment=scn['segment_file'],
                                       tiles=tiles, trailer=tail, files=files)
    if set(results) != {str(n) for n in (*range(1, 11), 21, 22)}:
        raise ValueError('Unexpected scenario set')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', required=True, type=Path)
    parser.add_argument('--fixture', required=True, type=Path)
    args = parser.parse_args()
    result = run(args.game)
    args.fixture.write_text(json.dumps(result, indent=2)+'\n')
    print(len(result), 'maps')
