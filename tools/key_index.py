"""C86. Merge verified menu scan fields with known in-game key branches."""
import argparse
import hashlib
import json
import struct
from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects
from import_game import decode_templates
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'


def index(game):
    exe = (game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown EXE')
    ds = read_le_objects(exe, INNER_MZ)[1][2]['payload']
    tables = [dict(offset_le3=p, values=list(ds[p:p+84])) for p in struct.unpack_from('<4I', ds, 0xb75a)]
    commands = {}
    for army in range(6):
        name = f'ARMY__0{army}.DAT'
        for t in decode_templates((game/name).read_bytes())['templates']:
            for cmd in t['commands']:
                if cmd['present']:
                    key = name, cmd['tooltip_offset']
                    item = commands.setdefault(key, dict(source=name, offset=key[1], scan=cmd['hotkey_scan_code'], uses=[]))
                    item['uses'].append([t['template_index'], cmd['slot']])
    menu = json.loads((DATA / 'original_menu_widgets.json').read_bytes())
    branches = [
        ('F10', 0x44, [0xc7ab, 0xfec6]), ('F12', 0x58, [0x151e3]),
        ('Tab', 0x0f, [0x9d87]), ('F1', 0x3b, [0x68d8]),
        ('F2', 0x3c, [0x10005]), ('F3', 0x3d, [0x10032])]
    return dict(translation_le1=0x18659, tables=tables, commands=list(commands.values()),
                exe_sha256=menu['exe_sha256'], keyboard_le1=0x40ee, current_word=0x1c35,
                menu=[dict(scan_le3=w['le3']+14, scan=w['scan_code'], action_le1=w['action_le1'])
                      for w in menu['widgets']],
                tick=[dict(entry_le1=0x9c57, key=k, scan=s, calls_le1=c) for k, s, c in branches],
                cancel_tool=dict(entry_le1=0x4d50, key='Esc', scan=1, calls_le1=[0x4938]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=DATA/'keys.json')
    args = parser.parse_args()
    args.output.write_text(json.dumps(index(args.game), indent=2)+'\n')
