"""C76. Execute the original FS assignments and indirect jumps with flat segments."""
import argparse
import hashlib
import sqlite3
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EIP

from indirect_jumps import EXE_SHA256, INNER_MZ, read_le_objects, wrk_sites


def check(db):
    files = dict(db.execute('SELECT name,payload FROM sources'))
    exe = files['NORWIND.EXE']
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected executable')
    code = read_le_objects(exe, INNER_MZ)[1][0]['payload']
    sites = wrk_sites(db, files, code)
    if len(sites) != 16:
        raise ValueError('Expected sixteen transfers')
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0, 0x80000)
    cpu.mem_write(0x40000, code)
    for address in (0x2ac5, 0x2c23):
        cpu.emu_start(0x40000 + address, 0x40000 + address + 10, count=1)
    for module, _, _, site, slot, target in sites:
        size = db.execute("""SELECT size FROM instructions WHERE module=? AND
            address=? AND view='flow-candidate'""", (module, site)).fetchone()
        if size != (6,):
            raise ValueError(f'Wrong instruction boundary at {module}:{site:X}')
        cpu.mem_write(0x20000, files[module])
        cpu.emu_start(0x20000 + site, 0x20000 + site + 6, count=1)
        if cpu.reg_read(UC_X86_REG_EIP) != target:
            raise ValueError(f'{module}:{site:X} failed via FS:{slot:X}')
    return len(sites)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    args = parser.parse_args()
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        print(f'{check(db)} WRK jumps verified')
