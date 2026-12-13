"""Extract the two live campaign widget tables and compare original screen backgrounds."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from PIL import Image, ImageChops, ImageStat
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
from interface_source import SCREENS, image, screens

ROOT = Path(__file__).resolve().parents[1]


def widget_tables(data):
    tables = []
    for start, limit in [(0xb1c4, 0xb3c9), (0xb3c9, 0xb50e)]:
        rows = []
        pos = start
        while pos + 4 <= limit and struct.unpack_from('<I', data, pos)[0] != 0xffffffff:
            if pos + 27 > limit:
                raise ValueError('Unterminated widget table')
            x, y, w, h, state, handler, param, tick, flags = struct.unpack_from('<4IBIIBB', data, pos)
            rows.append([x, y, w, h, state, handler, param, tick, flags])
            pos += 27
        if data[pos:pos+4] != bytes([255])*4:
            raise ValueError('Missing terminator')
        tables.append(dict(address=start, rows=rows))
    return tables


def extract(game):
    exe = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected executable')
    data = read_le_objects(exe, INNER_MZ)[1][2]['payload']
    tables = widget_tables(data)
    transitions = {8: ('turn', 'COLOR1.PAL'), 9: ('credits', 'FROM_AUT.PAL'),
                   13: ('victory', 'VICTORY.PAL')}
    records = []
    raw = (game / 'SCREENS.SCR').read_bytes()
    for index, (w, h, pixels) in enumerate(screens(raw)):
        name, palette = transitions.get(index, SCREENS.get(index, (None, None)))
        item = dict(index=index, size=[w, h], name=name, palette=palette,
                    indices_sha256=hashlib.sha256(pixels).hexdigest())
        if index in transitions:
            reference = f'docs/reference/unicorn/screen-{index}.png'
            dac_rgb = bytes((v & 252) | (v >> 6) for v in (game / palette).read_bytes())
            decoded = image(w, h, pixels, dac_rgb)
            with Image.open(ROOT / reference) as ref:
                if decoded.tobytes() != ref.convert('RGB').tobytes():
                    raise ValueError(f'Unicorn background mismatch {index}')
            item.update(unicorn_reference=reference, rgb_sha256=hashlib.sha256(decoded.tobytes()).hexdigest())
        if index in (4, 5, 6):
            reference = ('main-menu', 'save-slots', 'campaign-map')[index-4]
            ref = Image.open(ROOT / f'docs/reference/original-{reference}.png').convert('RGB')
            decoded = image(w, h, pixels, (game / palette).read_bytes())
            imported = Image.open(ROOT / f'assets/imported/interface/{name}.png').convert('RGB')
            if ImageChops.difference(decoded, imported).getbbox():
                raise ValueError(f'Incorrect imported background {index}')
            diff = ImageChops.difference(decoded, ref)
            item.update(reference=reference, mean_rgb_error=[round(x, 4) for x in ImageStat.Stat(diff).mean],
                        reference_rgb_sha256=hashlib.sha256(ref.tobytes()).hexdigest())
        records.append(item)
    return dict(source_sha256=EXE_SHA256, screens_sha256=hashlib.sha256(raw).hexdigest(),
                screens=records, tables=tables)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(extract(args.game), indent=2) + '\n')
