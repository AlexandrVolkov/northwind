"""C91. Reconcile partial WRK regions with actual transfers and producer data."""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import struct

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32
from unicorn.x86_const import UC_X86_REG_EDX, UC_X86_REG_EIP, UC_X86_REG_ESI, UC_X86_REG_ESP
from check_wrk_jumps import check
from indirect_jumps import INNER_MZ, read_le_objects, wrk_sites

ROOT = Path(__file__).resolve().parents[1]
MODULE = 'ARMY__02.WRK'


def audit(db):
    coverage = json.loads((ROOT/'docs/assembly-coverage.json').read_text())
    if coverage['annotation_sha256'] != hashlib.sha256(
            (ROOT/'data/reverse_engineering/annotations.json').read_bytes()).hexdigest():
        raise ValueError('Refresh assembly coverage first')
    files = dict(db.execute('SELECT name,payload FROM sources'))
    code = read_le_objects(files['NORWIND.EXE'], INNER_MZ)[1][0]['payload']
    partial = set()
    for m in coverage['modules']:
        name = m['module']
        if not name.endswith('.WRK'):
            continue
        if hashlib.sha256(files[name]).hexdigest() != m['sha256'] or m['byte_status'].get('unreviewed'):
            raise ValueError(name)
        partial.update((name, r['start'], r['end']) for r in m['regions'] if r['status'] == 'partial')
    jumps = check(db)
    for name, _, _, pc, _, _ in wrk_sites(db, files, code):
        partial.remove((name, pc, pc+6))

    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    cpu.mem_map(0, 0x80000)
    cpu.mem_write(0, code)
    cpu.mem_write(0x40000, files[MODULE])
    cpu.emu_start(0x2935, 0x293f, count=1)
    cpu.reg_write(UC_X86_REG_ESI, 0x50000)
    tables = json.loads((ROOT/'data/original_production.json').read_text())['tables']
    count = 0
    for name, entry in [('castle', 0x251), ('barracks', 0x32a), ('factory', 0xf74), ('stable', 0x1300)]:
        table = tables[name]
        start = table['table_offset']
        raw = bytes.fromhex(table['raw_header_hex'])
        if len(raw) != 7:
            raise ValueError(name)
        for row in table['entries']:
            cpu.reg_write(UC_X86_REG_ESP, 0x70000)
            cpu.mem_write(0x50022, bytes([row['template']]))
            cpu.emu_start(0x40000 + entry, 0xa889, count=128)
            if cpu.reg_read(UC_X86_REG_EIP) != 0xa889 or cpu.reg_read(UC_X86_REG_EDX) != 0x40000+start+len(raw):
                raise ValueError((name, row))
            raw += struct.pack('<BHB', row['template'], row['icon_frame'], row['interval'])
            count += 1
        raw += b'\xff'
        end = start + len(raw)
        if files[MODULE][start:end] != raw:
            raise ValueError(name)
        if name in ('castle', 'barracks'):
            partial.remove((MODULE, start, end))
    if partial:
        raise ValueError(partial)
    print(f'{jumps} jumps, {count} producer rows, all partial regions accounted for')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, required=True)
    with sqlite3.connect(parser.parse_args().db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        audit(db)
