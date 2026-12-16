"""C98. Real mouse drag to 4B79, and command selection at 4C46."""
import argparse
import json
from pathlib import Path
import struct

from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_EAX, UC_X86_REG_EIP, UC_X86_REG_ESP
from verify_campaign_marks import BASE, STOP, machine


def generate(game):
    cpu = machine(game)
    write = cpu.mem_write
    def put(a, *values):
        write(a, struct.pack(f'<{len(values)}I',*values))

    def run(entry, until=STOP):
        cpu.reg_write(UC_X86_REG_ESP, 0x80000)
        put(0x80000, STOP)
        cpu.emu_start(BASE+entry, until, count=200000)
        if cpu.reg_read(UC_X86_REG_EIP) != until:
            raise ValueError((entry,hex(cpu.reg_read(UC_X86_REG_EIP))))

    put(0x6aa, 0x40000)
    put(0x6ce, 0x50000)
    put(0x18ce, 0x30000)
    put(0x18de, 16,16)
    put(0xed20,0x60000)
    objects = []
    for i in range(24):
        x, y, layer = (i*5)%16, (i*7)%16, i%3
        owner, flags, active = i%2, (0,4,8,0,0)[i%5], int(i%7 != 0)
        objects.append([x,y,layer,owner,flags,active])
        p = 0x40000+64*(i+1)
        write(p+3, bytes([owner]))
        write(p+14, bytes([i,active]))
        put(0x50000+171*i+64,flags)
        put(0x30000+4*(layer*256+y*16+x),64*(i+1))
    for pc in (0x6a73, 0xa4a9, 0x6acd, 0x205fb, 0x1f3e9, 0x65df):
        write(BASE+pc, b'\xc3')
    # Substitute the widget allocation only, returning a fixed EDI.
    write(BASE+0xdf7e, b'\xbf' + struct.pack('<I', 0x72000) + b'\xc3')
    for j in range(24):
        put(0x40000+64*(j+1)+16, 128)
    drags = []
    for i in range(128):
        owner = i%2
        put(0x983+245*owner, 64*(25+owner))
        put(0x988+245*owner, 64*(1+owner))
        write(0x1972, bytes([owner]))
        put(0x1969, 0)
        write(0x1c87, bytes(1))
        write(0x4c, bytes([i % 16]))
        write(0x72000, bytes(32))
        x,y = (i*11)%16,(i//4*3)%16
        ex,ey = (i*3+1)%16,(i//8*5)%16
        write(0,bytes(18))
        write(0x60000, bytes([owner])+bytes(0x1a34))
        write(0x6007b+255-i%5+1,bytes([1])*(i%5))
        for j in range(24):
            write(0x40000+64*(j+1)+27,bytes([0]))
        points = []
        cpu.ctl_remove_cache(BASE+0x4b79, BASE+0x4b82)
        for a,b,buttons in [(x,y,3),(ex,ey,3),(ex,ey,1)]:
            put(0x1955,a*32+17,b*32+8)
            write(4,bytes([buttons]))
            run(0x4965, BASE+0x4b79 if buttons==1 else STOP)
            points.append([cpu.mem_read(0,1)[0],cpu.mem_read(0x1c86,1)[0]])
        drags.append([[x,y,ex,ey,owner,i%5], points, cpu.reg_read(UC_X86_REG_EAX),
                      [cpu.mem_read(0x40000+64*(j+1)+27,1)[0] for j in range(24)]])
        group = cpu.mem_read(0x1c88, 1)[0]
        cpu.emu_start(BASE+0x4b79, STOP, count=10000)
        if cpu.reg_read(UC_X86_REG_EIP) != STOP:
            raise ValueError(i)
        drags[-1].append([cpu.mem_read(0x609df, 1)[0], cpu.mem_read(0x6007b+group, 1)[0],
                          int.from_bytes(cpu.mem_read(0x1969, 4), 'little'),
                          cpu.mem_read(0x1c87, 1)[0], cpu.mem_read(0x4c, 1)[0],
                          int.from_bytes(cpu.mem_read(0x72018, 4), 'little'),
                          [cpu.mem_read(0x40000+64*(j+1)+27, 1)[0] for j in range(24)]])
    clicks = []
    for delay in (0, 1, 2, 127, 128, 129, 255):
        for i in range(32):
            write(0, bytes(18))
            write(3, bytes([delay, 9 if i & 8 else 1]))
            put(5, 0x40040 if i & 16 else 0)
            write(13, bytes([i & 7]))
            put(0x1946, 0x123456)
            put(0x1965, 0x987654, 0x40080)
            run(0x4965)
            def read32(address):
                return struct.unpack('<I', cpu.mem_read(address, 4))[0]
            clicks.append([delay, i, cpu.mem_read(3, 1)[0], read32(0x1946),
                           read32(0x1965), read32(0x1969)])
    orders = []
    put(0x18ee, 0x70000)
    put(0x18fe, 0x71000)
    put(0x1969, 0x40040)
    for mode in range(5):
        for grouped in (0, 1):
            for x in range(16):
                y = (x*7+2) % 16
                write(0, bytes(18))
                write(4, bytes([17]))
                put(5, 0x40080 if mode >= 2 else 0, 0x50000)
                put(0x40084, y*32+9, x*32+1)
                put(0x50040, 0x400 if mode == 4 else 0)
                write(13, bytes([17 if mode == 3 else 1]))
                write(0x40040, bytes([0xf0+x])*64)
                write(0x609df, bytes([1, 0, 37])+bytes([0xa5])*80)
                write(0x1c87, bytes([37, 0, grouped]))
                write(0x19c2, b'\x00')
                put(0x1955, x*32+7, y*32+9)
                put(0x71000, int(mode == 1))
                for p,cmd in [(0x1986,1),(0x1992,2),(0x199e,6 if mode >= 2 else 4),(0x19aa,8)]:
                    write(p, bytes([1, 0, 0, 0, cmd]))
                run(0x4965)
                orders.append([mode, grouped, x, y, cpu.mem_read(0x19c0, 1)[0],
                               cpu.mem_read(0x19c2, 1)[0], cpu.mem_read(0x40040, 64).hex(),
                               cpu.mem_read(0x609e0, 82).hex()])
    # 4E27 clears the previous target. 4E40 uses identity, not elapsed ticks.
    repeats = []
    messages = []
    write(BASE+0xedd5, b'\xc3')
    cpu.hook_add(UC_HOOK_CODE, lambda uc, *_: messages.append(uc.reg_read(UC_X86_REG_EAX) & 65535),
                 begin=BASE+0xedd5, end=BASE+0xedd5)
    write(0x1c89, b'\0')
    write(0x1972, b'\x01')
    write(0x19c0, b'\x50')
    for index in range(-1, 8):
        write(0x9ae+245, bytes(112))
        if index >= 0:
            write(0x9ae+245+14*index, bytes([0x93])+bytes(8)+bytes([1]))
        write(0x40040, bytes(64))
        run(0x4e27)
        sequence = []
        for tick, offset, kind in [(0,128,2), (1,192,2), (250,192,2), (2,128,10),
                                   (3,64,2), (4,128,2), (5,128,2), (6,192,1)]:
            messages.clear()
            write(0x19e4, bytes([tick]))
            write(0x19c2, bytes(1))
            write(4, bytes([9]))
            put(5, 0x40000+offset)
            write(0x40000+offset+3, bytes([3]))
            write(13, bytes([kind]))
            run(0x4e40)
            sequence.append([offset, kind, int.from_bytes(cpu.mem_read(14,4),'little')-0x40000,
                             cpu.mem_read(0x19c2,1)[0], int.from_bytes(cpu.mem_read(0x4005c,4),'little'),
                             list(messages), list(cpu.mem_read(0x9ae+245,112)[::14])])
        repeats.append(sequence)
    commands = []
    targets = []
    for pc in (0x50f4,0x4d50,0x53d3,0x52a6,0x4e40):
        write(BASE+pc, bytes([195]))
        cpu.ctl_remove_cache(BASE+pc, BASE+pc+32)
        cpu.hook_add(UC_HOOK_CODE, lambda uc,a,*_: targets.append(a-BASE),begin=BASE+pc,end=BASE+pc)
    put(0x18ee,0x70000)
    put(0x18fe,0x71000)
    put(0x1955,0,0)
    for i in range(512):
        targets.clear()
        write(0,bytes(18))
        write(4,bytes([5 if i&1 else 17]))
        put(5, 0x40040 if i&2 else 0, 0x50000)
        put(0x50040,0x400 if i&4 else 0)
        write(13,bytes([16 if i&8 else 0]))
        put(0x71000,1 if i&16 else 0)
        for p,mask,command in [(0x1986,32,1),(0x1992,64,2),(0x199e,128,6 if i&2 else 4),(0x19aa,256,8)]:
            write(p,bytes([int(bool(i&mask))]))
            write(p+4,bytes([command]))
        write(0x19c0,bytes([255]))
        run(0x4c46)
        commands.append([cpu.mem_read(4,1)[0],cpu.mem_read(0x19c0,1)[0],*targets])
    samples = []
    put(0x18ce, 0x30000, 0x30400, 0x30800, 0x32000)
    put(0x18e6, 512, 512)
    put(0x18ee, 0x33000)
    put(0x18fe, 0x34000)
    put(0x1906, 2, 1, 64, 32)
    put(0x1965, 0xf000f)
    write(0x1971, bytes([3, 0]))
    write(0x1ca8, bytes([1]))
    put(0x98c, 4)
    write(0x30000, bytes(3072))
    for i in range(512):
        x = (15, 16, 463, 464, 17, 45, 396, 639)[i % 8]
        y = (16, 463, 464, 15, 47, 96, 240, 479)[i//8 % 8]
        mode = (0, 40, 0, 1)[i//64 % 4]
        previous, buttons = i//4 % 4, (i*17//7)%4
        write(0, bytes([mode])+bytes(17))
        put(0x193a, previous)
        cpu.reg_write(UC_X86_REG_EBX, buttons)
        cpu.reg_write(UC_X86_REG_ECX, x)
        cpu.reg_write(UC_X86_REG_EDX, y)
        run(0x11538)
        cell = (max(0,x-16)//32+2) + (max(0,y-16)//32+1)*16
        for layer in range(3):
            put(0x30000+1024*layer+cell*4, 64*(layer+1) if (i*37//13) & (1 << layer) else 0)
            write(0x40040+64*layer+3, bytes([layer+1]))
            write(0x40040+64*layer+14, bytes([layer]))
            write(0x40040+64*layer+25, bytes([1 if i%5 else 0]))
            write(0x40040+64*layer+32, bytes([1]))
            put(0x50000+171*layer+64, (0, 4, 0x8000, 0x10000)[i//7%4])
        write(0x32000+cell, bytes([int(i%7 == 0)]))
        write(0x34000, bytes([int(i%11 == 0)]))
        run(0x486d, BASE+0x4929)
        samples.append([x,y,mode,previous,buttons,*struct.unpack('<4I',cpu.mem_read(0x1955,16)),
                        cpu.mem_read(4,1)[0],int.from_bytes(cpu.mem_read(5,4),'little'),cpu.mem_read(13,1)[0]])
    return dict(samples=samples, repeats=repeats, orders=orders, clicks=clicks, objects=objects, drags=drags, commands=commands)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--game', type=Path, required=True)
    p.add_argument('--fixture', type=Path, required=True)
    args = p.parse_args()
    args.fixture.write_text(json.dumps(generate(args.game),separators=(',',':'))+'\n')
