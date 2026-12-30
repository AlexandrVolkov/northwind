"""C167 remake-only frame aliases: native bear mechanics, existing warrior appearance."""
import argparse
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def make():
    path = ROOT / 'assets/imported/templates.json'
    templates = json.loads(path.read_text())['armies']
    raw = bytes.fromhex(templates['ARMY__05.DAT']['templates'][3]['raw_record_hex'])
    source = bytes.fromhex(templates['ARMY__01.DAT']['templates'][5]['raw_record_hex'])
    base, target = int.from_bytes(raw[0x48:0x4a], 'little'), int.from_bytes(source[0x48:0x4a], 'little')
    frames = []
    for offset in (0x4a, 0x4b):
        start = base + (raw[0x4a] * 8 if offset == 0x4b else 0)
        other = target + (source[0x4a] * 8 if offset == 0x4b else 0)
        for direction in range(8):
            for phase in range(raw[offset]):
                frames.append([start + direction * raw[offset] + phase,
                    other + direction * source[offset] + phase * source[offset] // raw[offset]])
    return {'format_version': 1, 'file': 'ARMY__05.DAT', 'template': 3,
        'picture_file': 'ARMY__01.DAT', 'picture_template': 5,
        'visual_adapter': 'Leshy uses the existing enchanted warrior pictures. Native bear direction, animation clock, movement and strike remain unchanged. ARMY05.SPR frame 230 is a text label.',
        'templates_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'atlas_metadata_sha256': hashlib.sha256((ROOT / 'assets/imported/battle_frames.json').read_bytes()).hexdigest(),
        'frames': frames}

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--write', action='store_true'); args = p.parse_args()
    result = json.dumps(make(), ensure_ascii=False, indent=2) + '\n'
    if args.write: (ROOT / 'data/remake_legend_pictures.json').write_text(result)
    else: print(result, end='')
