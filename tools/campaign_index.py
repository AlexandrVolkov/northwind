"""Build a campaign reference from the bundled EPI export and SCN files."""
import hashlib
import json
from pathlib import Path

from import_game import decode_scenario

ROOT = Path(__file__).resolve().parents[1]


def render(root=ROOT):
    imported = root/'assets/imported'
    episodes = json.loads((root/'data/original_episodes.json').read_text(encoding='utf-8'))['episodes']
    catalog = json.loads((imported/'catalog.json').read_text(encoding='utf-8'))['scenarios']
    scenarios = {s['file']: s for s in catalog}
    lines = ['# Эпизоды, сценарии и поселения', '',
             'Список собирает `python tools/campaign_index.py` из файлов репозитория. '
             'Координаты отсчитываются от нуля. Во всех таблицах сначала указан X, затем Y. '
             'Одинаковый номер сценария может встречаться в нескольких местах.', '',
             'Соседи рассчитаны по сетке EPI и направлениям из [процедуры выхода](campaign-transition.md). '
             'Таблица показывает геометрию без проверки проходимости, состояния героя и условий перехода.', '']
    used = set()
    for filename, episode in episodes.items():
        width, height = episode['width'], episode['height']
        grid = episode['area_ids']
        if len(grid) != height or any(len(row) != width for row in grid):
            raise ValueError(f'Invalid grid in {filename}')
        lines.extend([f'## {filename}', ''])
        for person in episode['people']:
            if person['name']:
                x, y = person['start_area']
                destination = f'сценарий {grid[y][x]}' if 0 <= x < width and 0 <= y < height else 'вне сетки'
                lines.append(f"- {person['name']} ({x}, {y}), {destination}")
        lines.extend(['', '| Место | Сценарий | Север | Запад | Юг | Восток |', '|---|---|---|---|---|---|'])
        for y, row in enumerate(grid):
            for x, number in enumerate(row):
                file = f'SCENA_{number:02}.SCN'
                if file not in scenarios:
                    raise ValueError(f'Missing {file}')
                used.add(file)
                neighbors = [f'{a},{b}' if 0 <= a < width and 0 <= b < height else '—'
                             for a, b in [(x,y-1), (x-1,y), (x,y+1), (x+1,y)]]
                lines.append(f'| {x},{y} | {file} | ' + ' | '.join(neighbors) + ' |')
        lines.append('')
    lines.extend(['## Имена в SCN', '',
                  'В записи длиной 114 байт имя занимает байты 37–56, поселение 94–113. '
                  'Нумерация слотов начинается с нуля. Пустые имена пропущены, номера сохранены. '
                  'Отдельное поле заголовка с названием сценария не установлено. '
                  '[DEMO1.DEM](demo-playback.md) содержит запись ввода мыши.', ''])
    for file in sorted(used):
        data = (imported/'campaign/scena'/file).read_bytes()
        scn = decode_scenario(data)
        if hashlib.sha256(data).hexdigest() != scenarios[file]['sha256'] or scn['map_file'] != scenarios[file]['map_file']:
            raise ValueError(f'Catalog mismatch for {file}')
        lines.extend([f"### {file} · {scn['map_file']}", '', '| Слот | Имя | Поселение |', '|---|---|---|'])
        for slot in scn['slots']:
            if slot['leader_name'] or slot['settlement_name']:
                lines.append(f"| {slot['slot_index']} | {slot['leader_name']} | {slot['settlement_name']} |")
        lines.append('')
    return '\n'.join(lines)


if __name__ == '__main__':
    (ROOT/'docs/campaign-index.md').write_text(render(), encoding='utf-8')
