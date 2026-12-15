"""C87. Join GAME.EPI cells to initial SCN slots and shared campaign rules."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from episode_source import parse_episode
from import_game import decode_scenario
from analyze_executable import INNER_MZ, EXE_SHA256, read_le_objects

ROOT = Path(__file__).resolve().parents[1]
STOCKS = ('metal', 'wood', 'gold', 'free_people')


def scenario(raw):
    scn = decode_scenario(raw)
    people = []
    for slot in scn['slots']:
        pos = slot['file_offset']
        army = raw[pos+1]
        people.append(dict(slot=slot['slot_index'], offset=pos, leader=slot['leader_name'],
                           settlement=slot['settlement_name'], character=raw[pos+19],
                           army=army, dat=scn['army_files'][army], dat_offset=15+army,
                           stocks=dict(zip(STOCKS, struct.unpack_from('<4I', raw, pos+21)))))
    return dict(map=scn['map_file'], slots=scn['slot_count'], participants=people)


def export(game):
    epi = (game/'GAME.EPI').read_bytes()
    episode = parse_episode(epi)
    exe = (game/'NORWIND.EXE').read_bytes()
    if hashlib.sha256(exe).hexdigest() != EXE_SHA256:
        raise ValueError('Unknown EXE')
    code, _, data = [o['payload'] for o in read_le_objects(exe, INNER_MZ)[1]]
    files = {'GAME.EPI': hashlib.sha256(epi).hexdigest(), 'NORWIND.EXE': EXE_SHA256}
    cells, scenarios = [], {}
    for y, row in enumerate(episode['area_ids']):
        for x, number in enumerate(row):
            name = f'SCENA_{number:02}.SCN'
            cells.append(dict(x=x, y=y, offset=358+y*episode['width']+x, id=number, scenario=name))
            if name in scenarios:
                continue
            raw = (game/name).read_bytes()
            files[name] = hashlib.sha256(raw).hexdigest()
            mission = scenarios[name] = scenario(raw)
            files[mission['map']] = hashlib.sha256((game/mission['map']).read_bytes()).hexdigest()
    bank = data[0x6bc6:data.index(0, 0x6bc6)].decode('ascii')
    files[bank] = hashlib.sha256((game/bank).read_bytes()).hexdigest()
    sounds = []
    for i in range(6):
        addr = 0x148dd + i*21 + 6
        if code[addr] != 0xb8:
            raise ValueError('Expected MOV EAX')
        sounds.append(dict(le1=addr+1, number=struct.unpack_from('<I', code, addr+1)[0]))
    return dict(format_version=1, sha256=files,
                episode=dict(file='GAME.EPI', width=episode['width'], height=episode['height'],
                             participants=episode['participant_count'], offsets=dict(width=0, height=1, participants=5),
                             cells=cells),
                scn_offsets=dict(slots=0, map=2, first=20, stride=114,
                                 relative=dict(army=1, character=19, leader=37, settlement=94,
                                               stocks={key:21+4*i for i,key in enumerate(STOCKS)})),
                scenarios=scenarios,
                shared=dict(source='NORWIND.EXE',
                            victory=dict(le1=0x110c8, state=3, minimum_clear_regions=code[0x11128],
                                         active_region_index=2, first_record_max=struct.unpack_from('<I',code,0x11142)[0],
                                         blocker=dict(other_participant=True, field_17_gt=1999,
                                                      field_59=0, excluded_relations=[3,4])),
                            defeat=dict(le1=0x44c0, state=2, current_state=0, leader_absent=True, timer=-1, tick=0),
                            ambient=dict(bank=bank, name_le3=0x6bc6, start_le1=0x148dd, sounds=sounds)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT/'data/campaign_missions.json')
    args = parser.parse_args()
    args.output.write_text(json.dumps(export(args.game), ensure_ascii=False, indent=2)+'\n', encoding='utf8')
