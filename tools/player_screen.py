"""C47: lossless named fields and CP866 messages from the two LE:3 player tables."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
from campaign_screens import widget_tables

FIELDS = ('x', 'y', 'width', 'height', 'state', 'handler', 'parameter', 'tick', 'flags')
TEXTS = {'already_selected': 0xdc69, 'hero_dead': 0xdc81}


def extract(game):
    exe = (game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected executable')
    data = read_le_objects(exe, INNER_MZ)[1][2]['payload']
    tables = []
    for table in widget_tables(data):
        start = table['address']
        records = [dict(zip(FIELDS, row, strict=True)) for row in table['rows']]
        packed = b''.join(struct.pack('<4IBIIBB', *(r[k] for k in FIELDS)) for r in records)+b'\xff'*4
        if packed != data[start:start+len(packed)]:
            raise ValueError(f'Widget mismatch at {start:X}')
        tables.append(dict(address=start, widgets=records))
    messages = {}
    for key, address in TEXTS.items():
        end = data.index(b'\xff', address, address+128)
        messages[key] = dict(address=address, text=data[address:end].decode('cp866'))
    return dict(source_sha256=EXE_SHA256, tables=tables, messages=messages)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(extract(args.game), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
