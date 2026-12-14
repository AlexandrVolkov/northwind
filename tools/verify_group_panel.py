"""Checks that OriginalGroupPanel.RowTemplate (scripts/OriginalGroupPanel.cs) is the widget record L3:472h of NORWIND.EXE that 59DE queues per kind of the group."""
import argparse
import re
from pathlib import Path

import analyze_executable as ae

ROW = 0x472


def row_template(game):
    data = (game / 'NORWIND.EXE').read_bytes()
    _, objects = ae.read_le_objects(data, ae.INNER_MZ)
    return objects[2]['payload'][ROW:ROW + 0x1e]


def port_template(source):
    text = source.read_text(encoding='utf-8')
    match = re.search(r'RowTemplate = Convert\.FromHexString\(([^;]+)\);', text)
    if not match: raise ValueError('RowTemplate not found')
    return bytes.fromhex(''.join(re.findall(r'"([0-9A-Fa-f]*)"', match.group(1))))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--game', type=Path, required=True)
    p.add_argument('--source', type=Path, default=Path(__file__).resolve().parents[1] / 'scripts/OriginalGroupPanel.cs'); args = p.parse_args()
    exe, port = row_template(args.game), port_template(args.source)
    print('L3:472', exe.hex(' ')); print('port  ', port.hex(' '))
    if exe != port: raise SystemExit('RowTemplate differs from L3:472h')
    print('OK')
