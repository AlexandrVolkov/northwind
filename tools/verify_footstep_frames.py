"""C52: drive a stride through the effect allocator, original WRK and indexed renderer."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_ESI as SI, UC_X86_REG_EFLAGS as FLAGS,
                               UC_X86_REG_ESP as SP, UC_X86_REG_EIP as IP)
from interface_source import spr_records
from verify_campaign_marks import BASE, EXE_SHA256, STOP, machine

ACTOR, DAT, EFFECT, WRK, BANK, FRAME = 0x20000, 0x21000, 0x30000, 0x40000, 0x80000, 0xa0000


def generate(game):
    cpu = machine(game)
    w, read = cpu.mem_write, cpu.mem_read
    def put(at, *values):
        w(at, struct.pack('<'+'I'*len(values), *values))

    def run(start, end=STOP):
        put(0x8000, STOP)
        cpu.reg_write(SP, 0x8000)
        cpu.emu_start(start, end, count=100000)
        if cpu.reg_read(IP) != end:
            raise ValueError((hex(start), hex(cpu.reg_read(IP))))

    dat = (game/'ARMY__00.DAT').read_bytes()
    wrk = (game/'ARMY__00.WRK').read_bytes()
    table = dat[2+int.from_bytes(dat[:2], 'little'):]
    w(WRK, wrk)
    w(0x50000, table)
    put(0x6ca, BANK)
    put(0x6d3, WRK, 0x50000)
    put(0x6b2, EFFECT)
    put(0x6c2, EFFECT+32768)
    put(0x1c49, DAT)
    put(0x18e6, 1024, 1024)
    put(0x68e, FRAME)
    put(0x35, 0x60000)
    put(0x11, 0x60010)
    for addr in (0x60000, 0x60010, BASE+0x3f32):
        w(addr, b'\xc3')

    def hook(uc, addr, size, _):
        if addr == 0x60000:
            log.append(uc.reg_read(AX)&255)
        else:
            uc.reg_write(AX, 3 if i%13 == 0 else 4)
            uc.reg_write(FLAGS, (uc.reg_read(FLAGS)&~64) | (0 if i%17 == 0 else 64))
    cpu.hook_add(UC_HOOK_CODE, hook, begin=0x60000, end=0x60010)

    # Synthetic literal rows expose the chosen frame, source row and clipping.
    offsets, rows = bytearray(), bytearray()
    for frame in range(25):
        offsets.extend(len(rows).to_bytes(3, 'little'))
        width = 32 if frame <= 16 else 62
        for y in range(width):
            rows.append(128+width)
            rows.extend((frame*11+x*3+y*7)&255 for x in range(width))
    w(BANK, struct.pack('<H', 25)+bytes(offsets+rows))
    # Keep the original SPR header and first 25 records intact for a second
    # comparison with transparent runs. Only the first 25 frames are addressed.
    archive = (game/'ARMY__00.SPR').read_bytes()
    records = spr_records(archive)
    prefix = 2+3*len(records)+sum(map(len, records[:25]))
    if prefix > 0x10000:
        raise ValueError('Unexpected footprint bank size')
    w(0x70000, archive[:prefix])
    opaque = {}
    for frame in range(1, 25):
        record = records[frame]
        width = 32 if frame <= 16 else 62
        opaque[frame] = []
        pos = cursor = 0
        while pos < len(record):
            token = record[pos]
            pos += 1
            length = token & 127
            if token & 128:
                for j in range(length):
                    opaque[frame].append(((cursor+j)%width, (cursor+j)//width, record[pos+j]))
                pos += length
            cursor += length
        if cursor > width*width:
            raise ValueError(frame)
    real = hashlib.sha256()
    digest = hashlib.sha256()
    pixels = hashlib.sha256()
    visible = 0
    blank = bytes([165])*(640*480)
    for i in range(384):
        log = bytearray()
        kind = [0x90, 0x81, 0x97][i%3] if i%19 else 255
        x = [0, 1, 127, 128, 143, 160, 512, 575, 576, 605, 1023, 1024][i//3%12]
        y = [0, 99, 118, 128, 155, 378, 562, 575, 590, 607, 1023, 1024][i//11%12]
        w(ACTOR, b'\x02')
        put(ACTOR+4, x, y)
        w(ACTOR+0x25, bytes([i%256, 2 if i%7 else 0, 4 if i%5 else 3]))
        w(DAT+0x57, b'\x01')
        w(DAT+0x4a, b'\x05')
        w(DAT+0xa2, bytes([kind]))
        w(EFFECT, b'\xff'+bytes(33))
        put(0x19e0, EFFECT)
        cpu.reg_write(SI, ACTOR)
        run(BASE+0x725c, BASE+0x72a5)
        log.extend(read(ACTOR+39, 1)+read(EFFECT, 34))
        put(0x190e, 128, 128)
        put(0xed10, 0)
        w(FRAME, blank)
        run(BASE+0x1d301)
        run(BASE+0x1d3a4)
        visible += int.from_bytes(read(0xed10, 4), 'little')
        pixels.update(read(FRAME, len(blank)))
        put(0x6ca, 0x70000)
        w(FRAME, blank)
        run(BASE+0x1d3a4)
        put(0x6ca, BANK)
        actual = read(FRAME, len(blank))
        expected = bytearray(blank)
        if read(EFFECT, 1)[0] != 255:
            sprite = int.from_bytes(read(EFFECT+3, 2), 'little')
            radius = 16 if sprite <= 16 else 31
            left = int.from_bytes(read(EFFECT+7, 4), 'little')-128-radius
            top = int.from_bytes(read(EFFECT+12, 4), 'little')-128-radius
            for dx, dy, color in opaque[sprite]:
                if 0 <= left+dx < 448 and 0 <= top+dy < 448:
                    expected[(16+top+dy)*640+16+left+dx] = color
        if actual != expected:
            raise ValueError(f'Original transparent sprite differs at case {i}')
        real.update(actual)
        if read(EFFECT, 1)[0] != 255:
            put(EFFECT+18, 1+i%2)
            cpu.reg_write(AX, 256)
            cpu.reg_write(SI, EFFECT)
            run(WRK+struct.unpack_from('<I', table, 7*(kind&127)+2)[0])
            log.extend(read(EFFECT, 34))
        digest.update(log)
    return dict(source_sha256=EXE_SHA256, dat=hashlib.sha256(dat).hexdigest(), wrk=hashlib.sha256(wrk).hexdigest(),
                spr=hashlib.sha256(archive).hexdigest(), original_pixels=real.hexdigest(),
                cases=384, visible=visible, records=digest.hexdigest(), pixels=pixels.hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, required=True)
    args = parser.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game), indent=2)+'\n')
