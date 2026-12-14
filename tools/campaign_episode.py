#!/usr/bin/env python3
"""Decode the campaign and demo episodes (GAME.EPI, DEMO.EPI, DEMO2.EPI; the original reads it into DS:1CC5, LE:1 3396..33BE, and checks it at 33C0).

Layout (docs/campaign-episode.md): +0 columns, +1 rows of the places of the campaign ([1CC5]/[1CC6]), +2/+3 the start place ([1CC7]/[1CC8]), +4 [1CC9] (the count of the army tables, loop 352F..367E of the loader 33C0), +5 [1CCA],
then from +6 the records of the participants of 16h bytes: a name of 14h bytes (CP866, padded with FFh) and the place of the participant (two bytes: x, y; [1CDF + 16h * k]); at +166h (DS:1E2B) the table of the maps of
the places (one byte per place, row by row). The remaining bytes (+16h * 3 + 6 .. +166h) are FFh."""
import argparse
import json
from pathlib import Path


def decode(data):
    columns, rows = data[0], data[1]
    names = []
    for k in range(3):
        at = 6 + 0x16 * k
        raw = data[at:at + 0x14]
        names.append({'name': raw.rstrip(b'\xff').decode('cp866'), 'place': [data[at + 0x14], data[at + 0x15]]})
    table = list(data[0x166:0x166 + columns * rows])
    return {'columns': columns, 'rows': rows, 'start': [data[2], data[3]], 'armies': data[4], 'field_5': data[5], 'participants': names,
            'maps': [table[r * columns:(r + 1) * columns] for r in range(rows)], 'tail': list(data[0x166 + columns * rows:]), 'size': len(data), 'raw_hex': data.hex()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--episode', choices=('GAME.EPI', 'DEMO.EPI', 'DEMO2.EPI'), default='GAME.EPI')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    name = args.episode.lower().replace('.', '_') + '.json'
    output = args.output or Path(__file__).resolve().parents[1] / 'assets/imported/campaign' / name
    output.write_text(json.dumps(decode((args.game / args.episode).read_bytes()), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
