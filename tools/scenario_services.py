"""DOS/DPMI boundary shared by the native map-loading checks."""
import hashlib
from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (UC_X86_REG_EAX as AX, UC_X86_REG_EBX as BX,
    UC_X86_REG_ECX as CX, UC_X86_REG_EDX as DX, UC_X86_REG_ESI as SI,
    UC_X86_REG_EDI as DI, UC_X86_REG_EFLAGS as FLAGS)


def install_services(cpu, state, used):
    reg, setreg, write = cpu.reg_read, cpu.reg_write, cpu.mem_write
    def interrupt(uc, number, user):
        def fail(error): setreg(AX, error); setreg(FLAGS, reg(FLAGS) | 1)
        if number == 0x31 and reg(AX) & 65535 == 0x600:
            address = ((reg(BX) & 65535) << 16) | (reg(CX) & 65535)
            length = ((reg(SI) & 65535) << 16) | (reg(DI) & 65535)
            state['calls'].append(f'L:{address}:{length}')
            setreg(FLAGS, reg(FLAGS) & ~1)
            if state['case'].get('fail_lock'): fail(0x8011)
            return
        if number == 0x31 and reg(AX) & 65535 == 0x501:
            length = ((reg(BX) & 65535) << 16) | (reg(CX) & 65535)
            state['calls'].append(f'A:{length}')
            if state['case']['fail_alloc']:
                fail(0x8012)
            else:
                setreg(BX, state.get('address', 0x400000) >> 16); setreg(CX, state.get('address', 0x400000) & 65535)
                handle = state.get('handle', 0x76543210)
                setreg(SI, handle >> 16); setreg(DI, handle & 65535)
                setreg(FLAGS, reg(FLAGS) & ~1)
            return
        if number != 0x21: raise ValueError(f'Interrupt {number:X}')
        function, handle = reg(AX) >> 8 & 255, reg(BX)
        setreg(FLAGS, reg(FLAGS) & ~1)
        opened = state['open']
        if function in (0x3d,0x3c):
            if function==0x3c and not state.get('writable'):raise ValueError('Scenario create service missing')
            p = reg(DX)
            name = bytes(cpu.mem_read(p, 260)).split(b'\0', 1)[0].decode('ascii').lower()
            state['calls'].append(('O:' if function==0x3d else 'C:')+name)
            data = state['opener'](name) if state.get('opener') else state['files'].get(name)
            if function==0x3c:
                data=bytearray();state['files'][name]=data
            if data is None: fail(2); return
            if state['case']['kind'] == 'real': used[name] = hashlib.sha256(data).hexdigest()
            h = state['next']; state['next'] += 1
            opened[h] = [data, 0]; setreg(AX, h)
        elif function in (0x3f, 0x40, 0x42, 0x3e):
            if handle not in opened: fail(6); return
            data, pos = opened[handle]
            if function == 0x40:
                if not state.get('writable'): raise ValueError('Scenario write service missing')
                buf=bytes(cpu.mem_read(reg(DX),reg(CX)))
                data[pos:pos+len(buf)]=buf
                opened[handle][1]+=len(buf);setreg(AX,len(buf))
            elif function == 0x3f:
                buf = data[pos:pos+reg(CX)]
                write(reg(DX), bytes(buf))
                opened[handle][1] += len(buf)
                setreg(AX, len(buf))
            elif function == 0x42:
                mode = reg(AX) & 255
                offset = ((reg(CX) & 65535) << 16) | (reg(DX) & 65535)
                if offset & 0x80000000: offset -= 0x100000000
                pos = (0, pos, len(data))[mode] + offset
                if pos < 0: fail(1); return
                opened[handle][1] = pos
                setreg(AX, (reg(AX) & ~65535) | (pos & 65535))
                setreg(DX, (reg(DX) & ~65535) | (pos >> 16))
            else: del opened[handle]
        else: raise ValueError(f'DOS function {function:X}')

    cpu.hook_add(UC_HOOK_INTR, interrupt)
