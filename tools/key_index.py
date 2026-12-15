"""C86. Merge verified menu scan fields with known in-game key branches."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'data'


def index():
    menu = json.loads((DATA / 'original_menu_widgets.json').read_bytes())
    branches = [
        ('F10', 0x44, [0xc7ab, 0xfec6]), ('F12', 0x58, [0x151e3]),
        ('Tab', 0x0f, [0x9d87]), ('F1', 0x3b, [0x68d8]),
        ('F2', 0x3c, [0x10005]), ('F3', 0x3d, [0x10032])]
    return dict(exe_sha256=menu['exe_sha256'], keyboard_le1=0x40ee, current_word=0x1c35,
                menu=[dict(scan_le3=w['le3']+14, scan=w['scan_code'], action_le1=w['action_le1'])
                      for w in menu['widgets']],
                tick=[dict(entry_le1=0x9c57, key=k, scan=s, calls_le1=c) for k, s, c in branches],
                cancel_tool=dict(entry_le1=0x4d50, key='Esc', scan=1, calls_le1=[0x4938]))


if __name__ == '__main__':
    (DATA / 'keys.json').write_text(json.dumps(index(), indent=2)+'\n')
