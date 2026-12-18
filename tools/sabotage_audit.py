"""C89. Join verifier names, ledger evidence and literal fixture paths in tests."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from test_native_mutations import MAP_SCRIPTS, BUILDINGS, WRK_CASES, PAYLOAD, DIPLOMACY, BATTLE, MENU, CLEAR_ROUTES, ECONOMY, MOVEMENT, CHANGES, HARVEST, LUMBERMILL, SERVICES, WORKERS

from replay_mutations import FIELDS, LIMITED, MASKS, names

OPERANDS = {"diplomacy_windows": DIPLOMACY} | BUILDINGS | PAYLOAD | BATTLE | MENU | CLEAR_ROUTES | ECONOMY | MOVEMENT | CHANGES | HARVEST | SERVICES | WORKERS
MAP_CHECKS = {name: rest for name, *rest in MAP_SCRIPTS}


def inventory():
    replays = set(names())
    tests = defaultdict(set)
    mapped = defaultdict(set)
    for path in (ROOT/'tests').rglob('*.cs'):
        for fixture in re.findall(r'tests/fixtures/([\w.-]+\.json)', path.read_text(encoding='utf8')):
            tests[fixture].add(path.relative_to(ROOT))
    regions = json.loads((ROOT/'data/reverse_engineering/annotations.json').read_bytes())['regions']
    for r in regions:
        for filename in r['evidence']:
            if filename.startswith('tools/verify_'):
                mapped[filename].update(Path(p) for p in r['evidence'] if p.endswith('.cs'))
                for item in r['evidence']:
                    if item.startswith('tests/fixtures/'):
                        mapped[filename].update(tests[Path(item).name])
    for path in sorted((ROOT/'tools').glob('verify_*.py')):
        name = path.stem[7:]
        direct = tests[name.replace('_', '-')+'.json']
        found = direct or mapped[path.relative_to(ROOT).as_posix()]
        state = 'открыто'
        if name in OPERANDS:
            a, old, new = OPERANDS[name]
            state = f'Unicorn {a:X}, {old:02X} → {new:02X}'
            if name == "block16_row_step": state += " и 17783 (direct)"
            if name in CLEAR_ROUTES:
                state += " (64 цели на свободной карте)"
        elif name in MAP_CHECKS:
            fixture, addr, old, new = MAP_CHECKS[name]
            state = f"Unicorn ARMY__03.WRK+{addr:X} {old:02X} → {new:02X} ({fixture})"
            if name == "object_scripts":
                state += " по сохранённым входам, генератор теперь использует tflags"

        elif name in WRK_CASES:
            state = ", ".join(f"Unicorn ARMY__{army:02}.WRK+{addr:X} {old:02X} → {new:02X}"
                              for army, addr, old, new, _ in WRK_CASES[name])
        elif name == "cfac_calls":
            state = "Unicorn ARMY__00.WRK+8C5 03 → 00 (AX=0)"
        elif name == "campaign_window_assets":
            state = "Unicorn 19481, шаг 639 вместо 640"
        elif name == "transition_screens":
            state = "Unicorn 1C4CB, палитра экрана 13 на экране 9"
        elif name == "work_358":
            state = "Unicorn 11221, смещение кадра 2 → 4 при событии 3 (только виджеты)"
        elif name == "menu_cycle":
            state = "Unicorn 18C94, фаза 0 → 2"
        elif name == "screen_exit":
            state = "Unicorn 32F9, AL=1 при вызове 11460"
        elif name == "campaign_audio":
            state = "Unicorn 1CC0C, EBX=2 при вызове микшера"
        elif name == "snapshot_route":
            state = "Unicorn 7459, сдвиг 5 → 6, синтетический снимок 8×8"
        elif name == "scenario_tail":
            state = "Unicorn 2E36, чтение 1025 вместо 1024"
        elif name == "entry_padding":
            state = "LE:1 XOR 1 в каждом байте заполнения и по краям пяти диапазонов"
        elif name == "le_data":
            state = "LE:1 XOR 1 в каждом байте девяти диапазонов данных"
        elif name == "participant_capacity":
            state = "Unicorn 2E4C, FAE8, FDBE (участники, сохранение, загрузка)"
        elif name == "route_reachability":
            state = "LE:1 7971, смещение перехода обнулено"
        elif name == "c27_digits":
            state = "LE:1 XOR 1 в 14AB, 1547, 14F7, 1596"
        elif name == "c27_watcom_banner":
            state = "LE:1 XOR 1 в 1CD, 1CE, 242, 246"
        elif name == "lumbermill":
            a, old, new = LUMBERMILL
            state = f"Unicorn ARMY__02.WRK+{a:X}, {old:02X} → {new:02X}"
        elif name in ('key_translation', 'route_preparation'):
            state = 'три замены операндов'
        elif name.startswith('c27_') and re.search(r'\bmutation\b', path.read_text(encoding='utf8')):
            state = 'встроенная проверка модели'
        fixture = name.replace('_', '-')
        if fixture in replays:
            detail = f"C# {FIELDS.get(fixture, 'seed')} XOR {MASKS.get(fixture, 1)}"
            if fixture in LIMITED:
                detail += " (первые 100)"
            state = detail if state == 'открыто' else state + ', ' + detail
        yield path, sorted(found), state


def render():
    rows = list(inventory())
    lines = ['# C89. Аудит намеренных поломок', '',
             f'Всего {len(rows)} проверок. Для {sum(bool(t) for _, t, _ in rows)} найдены ссылки на повтор C#. '
             f'Открытых строк — {sum(s == "открыто" for _, _, s in rows)}.', '',
             'Сначала учитывается буквальный путь к одноимённой фикстуре в C#, затем общая запись реестра. '
             'Прочерк означает, что связь нужно проверить вручную. Открытая строка не доказывает отсутствия исторических проверок.', '',
             'Для строк с адресами [тест](../tests/test_native_mutations.py) сначала воспроизводит эталон, '
             'затем меняет один операнд в памяти Unicorn и требует отличия результата. Ошибка выполнения не считается обнаружением. '
             "Для verify_sound сдвиг на 9 вместо 8 обязан дать расхождение с конвертером на WORK.FX, звук 18, значение 52. "
             "Для menu_button_hover проверяется точное расхождение кадров 254 и 255, для menu_orb — смена фазы с 3 на 2 при прежних остальных полях. "
             'Запуск через `NORTHWIND_GAME="$GAME" python -m unittest discover -s tests -p test_native_mutations.py`.', '',
             'У C27 отмечены встроенные сравнения вариантов модели. Они не заменяют отдельную проверку чувствительности C# к ошибкам. '
             'Для 18659 и 73F5 замены операндов входят в генераторы. Для остальных строк предстоит проверить воспроизводимость поломок.', '',
             'Для отметок C# [скрипт](../tools/replay_mutations.py) сначала запускает штатные методы сравнения с исходными данными. '
             'Затем во временном проекте он меняет один бит выбранного входа в указанной части выборки или во всех сценариях, если ограничение не задано. '
             'Эталонные хэши остаются прежними. Учитывается только отказ TestRunner.Check. '
             'Проверка измеряет чувствительность набора в целом. Она не утверждает, что каждый сценарий зависит от этого бита.', '',
             'После сборки и импорта проекта выполнить `python tools/replay_mutations.py --godot /путь/к/godot`.', '',
             'Повторить инвентаризацию через `python tools/sabotage_audit.py > docs/sabotage-audit.md`.', '',
             '| Генератор | Связанный тест C# | Проверка |', '|---|---|---|']
    for path, cases, state in rows:
        links = ', '.join(f'[{p.stem}](../{p.as_posix()})' for p in cases)
        lines.append(f'| [{path.stem}](../tools/{path.name}) | {links or "—"} | {state} |')
    return '\n'.join(lines)


if __name__ == '__main__':
    print(render())
