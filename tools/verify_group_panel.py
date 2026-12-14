"""Checks that OriginalGroupPanel.RowTemplate (scripts/OriginalGroupPanel.cs) is the widget record L3:472h of NORWIND.EXE that 59DE queues per kind of the group,
that LE:1 6B78 reads the colour tables [19F6] from FADE_COL.TAB (DS:220, 2000h bytes), and that every band of the exported army02_portraits_fade.png is the
portrait atlas with each opaque index passed through its FADE_COL table (E28F/1E153)."""
import argparse
import json
import re
from pathlib import Path

from PIL import Image

import analyze_executable as ae
from interface_source import spr_records

ROW = 0x472


def row_template(game):
    data = (game / 'NORWIND.EXE').read_bytes()
    _, objects = ae.read_le_objects(data, ae.INNER_MZ)
    return objects[2]['payload'][ROW:ROW + 0x1e]


def port_template(source, name='RowTemplate'):
    text = source.read_text(encoding='utf-8')
    match = re.search(name + r' = Convert\.FromHexString\(([^;]+)\);', text)
    if not match: raise ValueError(f'{name} not found')
    return bytes.fromhex(''.join(re.findall(r'"([0-9A-Fa-f]*)"', match.group(1))))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--game', type=Path, required=True)
    p.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1] / 'scripts/OriginalGroupPanel.cs'); args = p.parse_args()
    exe, port = row_template(args.game), port_template(args.source)
    print('L3:472', exe.hex(' ')); print('port  ', port.hex(' '))
    if exe != port: raise SystemExit('RowTemplate differs from L3:472h')
    data = (args.game / 'NORWIND.EXE').read_bytes(); _, objects = ae.read_le_objects(data, ae.INNER_MZ); l3 = objects[2]['payload']
    # 59DE ends with DEE4 on L3:297h (5950): size 1Eh, callback 5960, mode 2Ch, then the record 2A0h (callback 5CD9) that 608E finds with E03C (AX = FA2Ch).
    if l3[0x297:0x2a0] != bytes.fromhex('1e00000060590000 2c'.replace(' ', '')): raise SystemExit(f'block 297h is {l3[0x297:0x2a0].hex(" ")}')
    if objects[0]['payload'][0x594b:0x5955] != bytes.fromhex('be97020000e88f850000'): raise SystemExit('5950 does not queue the block 297h')
    info = port_template(args.source, 'InfoTemplate'); print('L3:2A0', l3[0x2a0:0x2be].hex(' '))
    if info != l3[0x2a0:0x2be]: raise SystemExit('InfoTemplate differs from L3:2A0h')
    data = (args.game / 'NORWIND.EXE').read_bytes(); _, objects = ae.read_le_objects(data, ae.INNER_MZ)
    code, ds = objects[0]['payload'], objects[1]['payload']
    # 6B78: mov edx, 220h; open; mov edx, [19F6h]; mov ecx, 2000h; read.
    if code[0x6b78:0x6b7d] != bytes.fromhex('ba20020000') or code[0x6b8d:0x6b98] != bytes.fromhex('8b15f6190000b900200000'):
        raise SystemExit('6B78 does not read [19F6] from DS:220h')
    if ds[0x220:0x22d] != b'fade_col.tab\0': raise SystemExit(f'DS:220h is {ds[0x220:0x22d]!r}')
    root = Path(__file__).resolve().parents[1] / 'assets/imported/interface'
    army = json.loads((root / 'interface.json').read_text(encoding='utf-8'))['armies'][0]; faded = army['faded_portraits']
    fade = (args.game / 'FADE_COL.TAB').read_bytes(); palette = (args.game / 'COLOR1.PAL').read_bytes()
    bands = Image.open(root / faded['atlas']).convert('RGBA')
    records = spr_records((args.game / 'ARMY__02.SPR').read_bytes()); w, h = faded['cell']; checked = 0
    for t in range(faded['tables']):
        table = fade[256 * (faded['first_table'] + t):256 * (faded['first_table'] + t + 1)]
        for k, sprite in enumerate(faded['sprites']):
            left, top = k % 8 * w, t * faded['band_height'] + k // 8 * h; record = records[sprite]; j = 0; at = 0
            while j < len(record):   # 1E153: a byte below 80h skips that many pixels, 80h + n draws n indices through the table
                b = record[j]; j += 1
                if b & 0x80:
                    for i in record[j:j + (b & 0x7f)]:
                        c = table[i]; want = (*palette[3 * c:3 * c + 3], 255); got = bands.getpixel((left + at % w, top + at // w))
                        if got != want: raise SystemExit(f'table {faded["first_table"] + t}, portrait {k}, pixel {at}: {got} != {want}')
                        at += 1; checked += 1
                    j += b & 0x7f
                else: at += b
    print(f'FADE_COL bands: {checked} drawn pixels OK')
    print('OK')
