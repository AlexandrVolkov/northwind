"""C48: identify leader icons, map overlays and actual first-map leader candidates."""
import argparse
import hashlib
import json
from pathlib import Path

from import_game import decode_objects, decode_scenario
from interface_source import make_atlas, spr_image, spr_records

ROOT = Path(__file__).resolve().parents[1]


def map_one():
    assets = ROOT/'assets/imported'
    campaign = assets/'campaign'
    tables = json.loads((assets/'templates.json').read_bytes())['armies']
    scn = decode_scenario((campaign/'scena/SCENA_01.SCN').read_bytes())
    found = []
    for slot in scn['slots']:
        objects = decode_objects((campaign/'obe'/slot['object_file'].upper()).read_bytes())
        for obj in objects:
            raw = bytes.fromhex(obj['raw_record_hex'])
            table = tables[scn['army_files'][raw[0]]]
            template = bytes.fromhex(table['templates'][raw[14]]['raw_record_hex'])
            if int.from_bytes(template[0x40:0x44], 'little') & 0xf08 != 0xf00:
                continue
            if 0 < raw[0x19] < 128 and (raw[0x14] != 0 or raw[0x19] > template[0x46]):
                found.append(dict(slot=slot['slot_index'], object_index=obj['record_index'],
                                  template=raw[14], file=slot['object_file']))
    return found


def convert(game, output):
    expected = json.loads((ROOT/'assets/imported/interface/interface.json').read_bytes())['source_sha256']
    sources = {}
    for name in ('HISTORY.SPR', 'COLOR1.PAL'):
        raw = (game/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected[name]:
            raise ValueError(f'Unexpected {name}')
        sources[name] = raw
    records = spr_records(sources['HISTORY.SPR'])
    output.mkdir(parents=True, exist_ok=True)
    groups = []
    for name, first, last, side in [('leaders', 32, 34, 16), ('overlays', 35, 43, 182)]:
        frames = [spr_image(records[index], side, side, sources['COLOR1.PAL']) for index in range(first, last+1)]
        sheet, cell = make_atlas(frames, 3)
        filename = f'history_{name}.png'
        sheet.save(output/filename)
        groups.append(dict(atlas=filename, first=first, count=len(frames), cell=cell, columns=3,
                           rgba_sha256=hashlib.sha256(sheet.tobytes()).hexdigest()))
    manifest = dict(source_sha256={name: expected[name] for name in sources},
                    history_records=len(records), groups=groups, map_one_candidates=map_one())
    (output/'history_frames.json').write_text(json.dumps(manifest, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--game', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    convert(args.game, args.output)
