"""C8: run the DOS screen reader and palette transitions, capture indexed backgrounds."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct

from PIL import Image
from unicorn import UC_HOOK_INTR, UC_HOOK_INSN
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EDX,
                               UC_X86_REG_EFLAGS, UC_X86_REG_EIP, UC_X86_REG_ESP,
                               UC_X86_INS_IN, UC_X86_INS_OUT)
from analyze_executable import INNER_MZ, read_le_objects
from interface_source import screens
from verify_campaign_marks import BASE, machine

FRAME = 0x90000


def capture(game, output):
    cpu = machine(game)
    exe = (game / 'NORWIND.EXE').read_bytes()
    _, runtime, data = [x['payload'] for x in read_le_objects(exe, INNER_MZ)[1]]
    files = {name: (game/name).read_bytes() for name in
             ('COLOR1.PAL', 'FROM_AUT.PAL', 'VICTORY.PAL', 'SCREENS.SCR')}
    decoded = screens(files['SCREENS.SCR'])
    source = BytesIO()
    dac = bytearray([63]*768)
    read = write = retrace = 0

    def dos(cpu, number, user):
        nonlocal source
        ax = cpu.reg_read(UC_X86_REG_EAX) & 65535
        cx = cpu.reg_read(UC_X86_REG_ECX)
        dx = cpu.reg_read(UC_X86_REG_EDX)
        if number != 0x21:
            raise ValueError(number)
        if ax >> 8 == 0x3d:
            name = runtime[dx:].split(b'\0', 1)[0].decode('ascii').upper()
            source = BytesIO(files[name])
            cpu.reg_write(UC_X86_REG_EAX, 7)
        elif ax >> 8 == 0x3f:
            chunk = source.read(cx)
            if len(chunk) != cx:
                raise ValueError('Short screen read')
            cpu.mem_write(dx, chunk)
            cpu.reg_write(UC_X86_REG_EAX, cx)
        elif ax >> 8 == 0x42:
            source.seek(((cx & 65535) << 16) | (dx & 65535), ax & 255)
        elif ax >> 8 == 0x3e:
            source.close()
        else:
            raise ValueError(hex(ax))
        cpu.reg_write(UC_X86_REG_EFLAGS, cpu.reg_read(UC_X86_REG_EFLAGS) & ~1)

    def inp(cpu, port, size, user):
        nonlocal retrace, read
        if port == 0x3da:
            retrace ^= 8
            return retrace
        if port != 0x3c9:
            raise ValueError(hex(port))
        read += 1
        return dac[read-1]

    def out(cpu, port, size, value, user):
        nonlocal read, write
        if port == 0x3c7:
            read = value*3
        elif port == 0x3c8:
            write = value*3
        elif port == 0x3c9:
            dac[write] = value
            write += 1
        elif port != 0x3c6:
            raise ValueError(hex(port))

    cpu.hook_add(UC_HOOK_INTR, dos)
    cpu.hook_add(UC_HOOK_INSN, inp, None, 1, 0, UC_X86_INS_IN)
    cpu.hook_add(UC_HOOK_INSN, out, None, 1, 0, UC_X86_INS_OUT)
    for addr in (0x3eea, 0x3df2, 0x14201, 0xfec6, 0x371b, 0x37a8, 0x15450,
                 0x18e05, 0x1cca6):
        cpu.mem_write(BASE+addr, b'\xc3')
    cpu.mem_write(0x68e, struct.pack('<I', FRAME))
    cpu.mem_write(0x686, struct.pack('<I', 0x60000))
    for slot, ptr, off in [(0xa07f, 0x61000, 0xa028), (0xa083, 0x62000, 0xa035)]:
        name = data[off:].split(b'\0', 1)[0].decode('ascii').upper()
        cpu.mem_write(slot, struct.pack('<I', ptr))
        cpu.mem_write(ptr, files[name])

    def segment(start, end, ret=None):
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        if ret is not None:
            cpu.mem_write(0x80000, struct.pack('<I', BASE+ret))
        cpu.emu_start(BASE+start, BASE+end, count=6000000)
        if cpu.reg_read(UC_X86_REG_EIP) != BASE+end:
            raise ValueError(f'Did not reach {end:X}')

    # Load COLOR1 with 3C08 and pass through the real state-4 return to 111.
    segment(0x3c08, 0x3c38)
    dac[:] = bytes([31])*768
    cpu.mem_write(0x1ec6, b'\x04')
    segment(0x325a, 0x18948, 0x11f)
    output.mkdir(parents=True, exist_ok=True)
    results = []
    for index, palette in [(8, 'COLOR1.PAL'), (9, 'FROM_AUT.PAL'), (13, 'VICTORY.PAL')]:
        if index == 8:
            first = bytes(cpu.mem_read(FRAME, 640*480))
            cpu.mem_write(FRAME, bytes(640*480))
            segment(0x19877, 0x19c0e)
            if cpu.mem_read(FRAME, 640*480) != first:
                raise ValueError('The two readers of screen 8 disagree')
        if index == 9:
            segment(0x1c4c9, 0x1c4e3)
        if index == 13:
            segment(0x1cf11, 0x1cf40)
        w, h, expected = decoded[index]
        pixels = bytes(cpu.mem_read(FRAME, w*h))
        if pixels != expected or dac != bytes(v >> 2 for v in files[palette]):
            raise ValueError(f'Screen {index} indices or palette mismatch')
        image = Image.frombytes('P', (w, h), pixels)
        image.putpalette(bytes((v << 2) | (v >> 4) for v in dac))
        if index == 9:
            original = Path(__file__).resolve().parents[1]/'assets/imported/credits/background.png'
            with Image.open(original) as reference:
                if image.convert('RGB').tobytes() != reference.convert('RGB').tobytes():
                    raise ValueError('Screen 9 differs from the validated credits background')
        image.save(output/f'screen-{index}.png')
        results.append(dict(screen=index, palette=palette,
                            indices_sha256=hashlib.sha256(pixels).hexdigest(),
                            dac_sha256=hashlib.sha256(dac).hexdigest()))
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(capture(args.game, args.output), indent=2))
