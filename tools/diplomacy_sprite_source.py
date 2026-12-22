#!/usr/bin/env python3
"""Export the pictures of the message windows: the relation icons 359/360 of WORK.SPR (through FADE_COL.TAB, E5AB walks +10 over 4..0Eh), the portraits 195..226
(their +10 stays 8: ECC8 only passes the mouse on) and FONT_01.FNT through the tables 2..0Eh (the lines of the windows and the popups, 6CD6 with EBP = [19F6] + 100h * +10)."""
import argparse
import hashlib
import json
from pathlib import Path

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
from PIL import Image

from interface_source import glyphs, image as indexed, make_atlas, spr_image, spr_records

ICON_TABLES, FONT_TABLES, PORTRAITS = range(4, 0xf), range(2, 0xf), range(195, 227)


def bands(sheets):
    """One atlas under the other: a band per table."""
    out = Image.new('RGBA', (sheets[0].width, sheets[0].height * len(sheets)), (0, 0, 0, 0))
    for k, sheet in enumerate(sheets):
        out.paste(sheet, (0, k * sheet.height))
    return out


def faded(game: Path, output: Path, records, palette):
    fade = (game / 'FADE_COL.TAB').read_bytes()
    table = lambda t: fade[256 * t:256 * (t + 1)]
    icons = [make_atlas([spr_image(records[i], 32, 32, palette, table(t)) for i in (359, 360)], 8) for t in ICON_TABLES]
    bands([a for a, _ in icons]).save(output / 'icons_fade.png')
    portraits, cell = make_atlas([spr_image(records[i], 64, 70, palette, table(8)) for i in PORTRAITS], 8)
    portraits.save(output / 'portraits.png')
    font = glyphs((game / 'FONT_01.FNT').read_bytes())
    height, span = max(t + h for t, w, h, _ in font.values()), max(w for t, w, h, _ in font.values())
    sheets = []
    for t in FONT_TABLES:
        sheet = Image.new('RGBA', (16 * span, 16 * height), (0, 0, 0, 0))
        for code, (top, width, rows, pixels) in font.items():
            if width and rows:
                sheet.paste(indexed(width, rows, bytes(table(t)[v] if v else 0 for v in pixels), palette, True), (code % 16 * span, code // 16 * height + top))
        sheets.append(sheet)
    bands(sheets).save(output / 'font_fade.png')
    return dict(
        faded_icons=dict(atlas='icons_fade.png', cell=list(icons[0][1]), sprites=[359, 360], first_table=ICON_TABLES[0], tables=len(ICON_TABLES), band_height=icons[0][0].height),
        portraits=dict(atlas='portraits.png', cell=list(cell), sprites=list(PORTRAITS), first_table=8, tables=1, band_height=portraits.height),
        faded_font=dict(atlas='font_fade.png', cell=[span, height], first_table=FONT_TABLES[0], tables=len(FONT_TABLES), band_height=16 * height))


def export(game: Path, output: Path):
    exe = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown executable')
    _, objects = read_le_objects(exe, INNER_MZ)
    code, data = objects[0]['payload'], objects[2]['payload']
    widget = data[0x3c01:0x3c01 + 30]
    if widget[0] != 0x85 or widget[0x12:0x16] != bytes((32, 32, 255, 0)):
        raise ValueError('Diplomacy icon widget dimensions or sprite bank changed')
    if code[0xeb59:0xeb62] != bytes.fromhex('3c 01 66 15 66 01 66 89 47'):
        raise ValueError('Relation icon selector changed')
    raw = (game / 'WORK.SPR').read_bytes()
    records = spr_records(raw)
    raw_palette = (game / 'COLOR1.PAL').read_bytes()
    palette = bytes((v & 252) | (v >> 6) for v in raw_palette)
    output.mkdir(parents=True, exist_ok=True)
    entries = []
    for number, label in ((359, 'голубь'), (360, 'скрещённые мечи')):
        image = spr_image(records[number], 32, 32, palette)
        filename = f'{number}.png'
        image.save(output / filename)
        entries.append(dict(sprite=number, file=filename, label=label, width=32, height=32,
                            record_bytes=len(records[number]), rgba_sha256=hashlib.sha256(image.tobytes()).hexdigest()))
    manifest = dict(format_version=1, source='WORK.SPR', source_sha256=hashlib.sha256(raw).hexdigest(),
                    palette='COLOR1.PAL', palette_sha256=hashlib.sha256(raw_palette).hexdigest(),
                    executable_sha256=EXE_SHA256, widget_le3=0x3c01, selector_le1=0xeb45, icons=entries, **faded(game, output, records, raw_palette))
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', required=True, type=Path)
    parser.add_argument('--output', type=Path, default=Path('assets/imported/diplomacy'))
    args = parser.parse_args()
    result = export(args.game, args.output)
    print(f'Exported {len(result["icons"])} diplomacy icons')
