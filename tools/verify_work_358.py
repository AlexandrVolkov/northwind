"""C5: test suspected WORK 358 consumers against the local executable."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from PIL import Image
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                               UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_ESI,
                               UC_X86_REG_EBP, UC_X86_REG_EFLAGS)
from analyze_executable import INNER_MZ, read_le_objects
from interface_source import spr_records
from verify_campaign_marks import BASE, STOP, machine

ROOT = Path(__file__).resolve().parents[1]
BUFFER = 0x50000


def check_rle_widths(game, records):
    """Stop on the first run crossing a scanline, before byte wrap can hide it."""
    cpu = machine(game)
    cpu.mem_write(BASE+0x3eea, b'\xc3')
    cpu.mem_write(0x68e, struct.pack('<I', 0x90000))
    cpu.mem_write(0x70000, bytes(range(256)))
    cpu.mem_write(0x80000, struct.pack('<I', STOP))

    def after_sub(uc, address, size, _):
        if uc.reg_read(UC_X86_REG_EFLAGS) & 1:
            uc.emu_stop()

    # Instructions immediately after SUB AL,CL or SUB CH,AL in the two blitters.
    stops = (0x1e0ca, 0x1e0d3, 0x1e110, 0x1e118)
    for at in stops:
        cpu.hook_add(UC_HOOK_CODE, after_sub, begin=BASE+at, end=BASE+at)

    def fits(entry, index, width, height):
        for reg, value in ((UC_X86_REG_EAX, 0), (UC_X86_REG_EBX, 0), (UC_X86_REG_ECX, width),
                           (UC_X86_REG_EDX, height), (UC_X86_REG_ESI, BUFFER),
                           (UC_X86_REG_EBP, 0x70000), (UC_X86_REG_ESP, 0x80000)):
            cpu.reg_write(reg, value)
        cpu.mem_write(BUFFER, records[index])
        cpu.emu_start(BASE+entry, STOP, count=20000)
        ip = cpu.reg_read(UC_X86_REG_EIP)
        if ip == STOP:
            if index == 359 and cpu.reg_read(UC_X86_REG_ESI) != BUFFER+len(records[index]):
                raise ValueError('Control 359 did not consume the entire record')
            return True
        if ip-BASE not in stops:
            raise ValueError(f'Unexpected RLE stop {ip:x}')
        return False

    for entry in (0x1e098, 0x1e0de):
        if not fits(entry, 359, 32, 32):
            raise ValueError(f'Control 359 did not decode at {entry:x}')
        for width in range(1, 256):
            if fits(entry, 358, width, 3):
                raise ValueError(f'Check possible RLE width {width} at {entry:x}')
    print('Both RLE blitters cross a row within three rows at all 255 widths for 358.')


def check_widget_events(cpu, ds):
    # The normal and three-frame buttons both write +17h. Test all event bytes.
    length = struct.unpack_from('<I', ds, 0x3e8f)[0]
    widgets = [ds[pos:pos+30] for pos in range(0x3e98, 0x3e98+length, 30)]
    buttons = [w for w in widgets if int.from_bytes(w[12:16], 'little') in (0x1132f, 0x11364, 0x11397)]
    if [int.from_bytes(w[26:28], 'little') for w in buttons] != [351, 354]*3:
        raise ValueError('Unexpected three-state widgets')
    cpu.mem_write(0x80000, struct.pack('<I', STOP))
    cpu.mem_write(0x19e7, b'\x01')

    def event(start, record, number, end=STOP):
        cpu.mem_write(BUFFER, record)
        cpu.mem_write(BUFFER+3, bytes([number]))
        cpu.reg_write(UC_X86_REG_ESI, BUFFER)
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        cpu.emu_start(BASE+start, end, count=80)
        if cpu.reg_read(UC_X86_REG_EIP) != end:
            raise ValueError(hex(start))
        return cpu.mem_read(BUFFER, 30)

    pairs = [(0xec21, 228), (0x11150, 230), (0x11244, 316), (0x11280, 318),
             (0x1129b, 320), (0x112af, 322), (0x112c3, 324), (0x112e5, 348),
             (0x11305, 350), (0x11416, 328)]
    for n in range(256):
        for start, base in pairs:
            row = event(start, bytes(30), n, BASE+start+10)
            frame = int.from_bytes(row[23:25], 'little')
            if frame != base-(n == 1):
                raise ValueError((hex(start), n, frame))
        for w in buttons:
            base = int.from_bytes(w[26:28], 'little')
            start = int.from_bytes(w[12:16], 'little')
            # Run MOVZX and CALL, stopping before the event-specific continuation.
            row = event(start, w, n, BASE+start+9)
            frame = int.from_bytes(row[23:25], 'little')
            if frame != base+{1: 1, 3: 2}.get(n, 0):
                raise ValueError((hex(start), n, frame))
        # 357 is a fixed background. The diplomacy widget has a different field
        # (+15h) and calls E5AB, not the decrementing 111C5.
        bg = ds[0x410e:0x410e+30]
        if event(int.from_bytes(bg[12:16], 'little'), bg, n)[23:25] != struct.pack('<H', 357):
            raise ValueError('Background changed')
        icon = bytearray(ds[0x3c01:0x3c01+30])
        icon[21:23] = struct.pack('<H', 359)
        cpu.reg_write(UC_X86_REG_EAX, 0xe04)
        if event(0xe5ab, bytes(icon), n)[21:23] != icon[21:23]:
            raise ValueError('Diplomacy icon changed')


def check_reference(game, records, manifest):
    # No guessed dimensions for 358. Compare horizontal 16-pixel fragments with
    # at least five different palette indices, using two known buttons as controls.
    source = (game/'COLOR1.PAL').read_bytes()
    if hashlib.sha256(source).hexdigest() != manifest['palette_sha256']:
        raise ValueError('Unexpected COLOR1.PAL')
    palette = bytes((v & 252) | (v >> 6) for v in source)
    samples = {}
    for index in (351, 354, 358):
        data = records[index]
        samples[index] = {b''.join(palette[j*3:j*3+3] for j in data[k:k+16])
                          for k in range(len(data)-15) if len(set(data[k:k+16])) >= 5}
    controls = False
    paths = sorted((ROOT/'docs/reference').glob('original-*.png'))
    for path in paths:
        with Image.open(path) as image:
            data = image.convert('RGB').tobytes()
            stride = image.width*3
        hits = {index: set() for index in samples}
        for start in range(0, len(data), stride):
            row = {data[j:j+48] for j in range(start, start+stride-45, 3)}
            for index, fragments in samples.items():
                hits[index].update(row.intersection(fragments))
        if path.name == 'original-work-menu-panel.png':
            controls = bool(hits[351] and hits[354])
        if hits[358]:
            print(f'Inspect {path.name}: {len(hits[358])} candidate fragments of 358')
    if not controls:
        raise ValueError('Reference search did not recover the two known buttons')
    print(f'Compared {len(samples[358])} distinct fragments of 358 against {len(paths)} screenshots.')


def check(game):
    raw = (game / 'WORK.SPR').read_bytes()
    manifest = json.loads((ROOT / 'assets/imported/work_large/manifest.json').read_text())
    if hashlib.sha256(raw).hexdigest() != manifest['source_sha256']:
        raise ValueError('Unexpected WORK.SPR')
    records = spr_records(raw)
    check_rle_widths(game, records)
    check_reference(game, records, manifest)
    data = records[358]
    print('Record bytes, trailing zeroes:', len(data), len(data)-len(data.rstrip(b'\0')))
    cpu = machine(game)
    cpu.reg_write(UC_X86_REG_ESP, 0x80000)
    ds = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']

    check_widget_events(cpu, ds)
    # Full byte domain. MOVZX at EB45 clears the high byte before loading AL.
    for relation in range(256):
        cpu.reg_write(UC_X86_REG_EAX, relation)
        cpu.reg_write(UC_X86_REG_EDI, BUFFER)
        cpu.emu_start(BASE+0xeb59, BASE+0xeb63, count=5)
        image = struct.unpack('<H', cpu.mem_read(BUFFER+21, 2))[0]
        if image != 358+max(1, relation):
            raise ValueError(f'Diplomacy image {image} at relation {relation}')

    calls = []

    def draw(cpu, address, size, data):
        calls.append((address-BASE, *(cpu.reg_read(r) for r in
                      (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EDI))))

    for address in (0x1d7af, 0x3eea, 0x1e133):
        cpu.mem_write(BASE+address, b'\xc3')
        cpu.hook_add(UC_HOOK_CODE, draw, begin=BASE+address, end=BASE+address)

    length = struct.unpack_from('<I', ds, 0x3e8f)[0]
    sliders = []
    for pos in range(0x3e98, 0x3e98+length, 30):
        if ds[pos] != 0x8c:
            continue
        sliders.append(pos)
        record = bytearray(ds[pos:pos+30])
        x, y = struct.unpack_from('<II', record, 4)
        width, color = record[18], record[22]
        for i in range(300):
            maximum = 1+i%255
            current = (i*13) % (maximum+1)
            record[20:22] = bytes([current, maximum])
            cpu.mem_write(BUFFER, bytes(record))
            cpu.reg_write(UC_X86_REG_EDI, BUFFER)
            calls.clear()
            cpu.emu_start(BASE+0xe0b2, BASE+0xe4f4, count=128)
            split = x+width*current//maximum
            expected = [(0x1d7af, x, y, split, y, color),
                        (0x1d7af, split, y, x+width, y, 0),
                        (0x3eea, x, y, width, 1, BUFFER)]
            if cpu.reg_read(UC_X86_REG_EIP) != BASE+0xe4f4 or calls != expected:
                raise ValueError(f'Unexpected slider path {pos:X}, case {i}: {calls}')
    if sliders != [0x3f2e, 0x3f4c, 0x3fc4, 0x3fe2, 0x405a, 0x4078, 0x412c, 0x414a]:
        raise ValueError(sliders)
    print('4608 widget events, 256 ADC results and 2400 slider traces matched. No 358.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    check(parser.parse_args().game)
