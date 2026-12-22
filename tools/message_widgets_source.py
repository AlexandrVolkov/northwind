"""Export of the widgets and the message table of LE:3 for the windows of the messages (OriginalMessageWindow).

EFB..3AFF: the 153 records of 13h bytes (+0 the text, +4 the sound, +8 the handler, +0Ch the duration, +10h the kind, +11h/+12h the answers)
and the strings they point to; 3B27..3CFC: the blocks of the four windows, the pieces they queue and the popup 3CDE; 1B3: the button «Дипломатия».
The offsets stay those of LE:3 (no relocation).
"""
import argparse
import hashlib
import json
from pathlib import Path

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects

RANGES = ((0x1b3, 0x1d1), (0xefb, 0x3cfc))


def export(game: Path) -> dict:
    raw = (game / 'NORWIND.EXE').read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXE_SHA256:
        raise ValueError('Unexpected NORWIND.EXE')
    data = read_le_objects(raw, INNER_MZ)[1][2]['payload']
    return dict(source_sha256=EXE_SHA256, object='LE:3', types=153, ranges=[dict(at=a, hex=data[a:b].hex()) for a, b in RANGES])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('data/message_widgets.json'))
    args = parser.parse_args()
    args.output.write_text(json.dumps(export(args.game), indent=1) + '\n', encoding='utf-8')
