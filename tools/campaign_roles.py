"""C49: export initial participant state from the bundled scenarios, before player selection."""
import argparse
import hashlib
import json
from pathlib import Path

from import_game import decode_scenario

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT/'assets/imported/campaign/scena'
MAPS = (*range(1, 11), 21, 22)
CHARACTERS = {0: 'игрок', 1: 'поселение', 2: 'маг', 4: 'орда', 5: 'поселение',
              6: 'звери', 7: 'поселение', 8: 'поселение'}


def export_map(number, source=SCENARIOS):
    name = f'SCENA_{number:02}.SCN'
    raw = (source/name).read_bytes()
    scenario = decode_scenario(raw)
    count = scenario['slot_count']
    if not 1 <= count <= 16:
        raise ValueError(f'{name}: invalid participant count')
    slots = []
    for slot in scenario['slots']:
        record = bytes.fromhex(slot['raw_record_hex'])
        army, character = record[1], record[0x13]
        if army >= len(scenario['army_files']) or character not in CHARACTERS:
            raise ValueError(f"{name}: unsupported army or character at {slot['slot_index']}")
        mask = int.from_bytes(record[15:19], 'little')
        relations = list(record[0x3a:0x4a])
        relations[count-1] = 1  # 26D6, including the last participant's own row.
        slots.append(dict(slot=slot['slot_index'], name=slot['leader_name'], character=character,
                          army=army, dat=scenario['army_files'][army], war_mask=mask,
                          enemies=[q for q in range(count) if mask & (1 << q)], relations=relations))
    return dict(map=number, file=name, sha256=hashlib.sha256(raw).hexdigest(), participants=slots)


def export():
    return dict(format_version=1, scenarios=[export_map(number) for number in MAPS])


def table(data):
    lines = ['# Участники сценариев', '',
             'Таблица построена командой `python tools/campaign_roles.py`. '
             'В каждой строке приведена исходная маска войны со стороны этого участника. '
             'Если он выбран игроком через 1972, его характер становится 0. '
             'Номера слотов начинаются с нуля. Прочерк означает пустое имя или отсутствие войны.',
             '', 'У всех карт общее [условие победы и поражения](campaign-roles.md). '
             'Враг по маске войны и препятствие для победы определяются разными проверками. '
             'Самостоятельной цели уничтожить замок определённого слота в 110C8 нет.']
    for scenario in data['scenarios']:
        lines += ['', f"## Карта {scenario['map']}", '',
                  '| Слот | Имя | Характер SCN | Армия +1 | Таблица | Враги по маске |',
                  '| ---: | --- | --- | ---: | --- | --- |']
        for p in scenario['participants']:
            enemies = ', '.join(map(str, p['enemies'])) or '—'
            lines.append(f"| {p['slot']} | {p['name'] or '—'} | {p['character']} ({CHARACTERS[p['character']]}) "
                         f"| {p['army']} | `{p['dat']}` | {enemies} |")
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT/'data/campaign_roles.json')
    parser.add_argument('--table', type=Path, default=ROOT/'docs/campaign-participants.md')
    args = parser.parse_args()
    data = export()
    args.output.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
    args.table.write_text(table(data), encoding='utf-8')
