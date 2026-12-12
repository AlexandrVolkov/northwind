"""C40: export the three campaign counters and the map window font mapping."""
import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image
from interface_source import glyphs, image, spr_image, spr_records

OUTPUT = Path('assets/imported/interface')
ICONS = (0x137, 0x138, 0x139)
FONT = 'font_menu2_color1.png'


def convert(game, output):
    output.mkdir(exist_ok=True, parents=True)
    palette = (game/'COLOR1.PAL').read_bytes()
    sprites = spr_records((game/'WORK.SPR').read_bytes())
    atlas = Image.new('RGBA', (96, 16))
    for column, index in enumerate(ICONS):
        atlas.paste(spr_image(sprites[index], 32, 16, palette), (column*32, 0))
    atlas.save(output/'campaign_resources.png')

    # Share the MENU2.FNT atlas exported by interface_source when already present.
    font = glyphs((game/'MENU2.FNT').read_bytes())
    width = max(w for _, w, _, _ in font.values())
    height = max(top+h for top, _, h, _ in font.values())
    sheet = Image.new('RGBA', (width*16, height*16))
    for index, (top, w, h, pixels) in font.items():
        if w and h:
            sheet.paste(image(w, h, pixels, palette, True), (index%16*width, index//16*height+top))
    if (output/FONT).exists():
        with Image.open(output/FONT) as current:
            if current.size != sheet.size or current.convert('RGBA').tobytes() != sheet.tobytes():
                raise ValueError('Existing shared MENU2 atlas differs from the source')
    else:
        sheet.save(output/FONT)
    result = dict(format_version=1, palette='COLOR1.PAL',
                  sources={name: hashlib.sha256((game/name).read_bytes()).hexdigest()
                           for name in ('WORK.SPR', 'MENU2.FNT', 'COLOR1.PAL')},
                  resources=dict(atlas='campaign_resources.png', ids=list(ICONS), cell=[32, 16]),
                  font=dict(atlas=FONT, columns=16, cell=[width, height], line_step=18,
                            advance_extra=1, newline=13, color_prefix=126, end=255,
                            entry_fields=['x', 'y', 'width', 'height', 'top'],
                            by_code=[]))
    for code in range(256):
        index = code if code < 0xb0 else code-0x30
        top, w, h, _ = font[index]
        result['font']['by_code'].append([index%16*width, index//16*height+top, w, h, top])
    (output/'campaign_window.json').write_text(json.dumps(result, separators=(',', ':'))+'\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    convert(args.game, args.output)
