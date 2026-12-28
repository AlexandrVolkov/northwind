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


OTHER_CHECKS = {
    "campaign_hour": "C# campaign-hour: XOR 1 первого байта ожидаемого хеша, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py)",
    "lab_world": "C# campaign-hour: XOR 1 поля оставшейся оплаты лаборатории, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py)",
    "talk_world": "C# campaign-hour: XOR 1 отношения к соседу после знакомства, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py)",
    "player_research": "C# player-research: XOR 1 ожидаемой цены первого исследования, эталон проходит, поломка отклоняется; [world_fixture_mutations](../tools/world_fixture_mutations.py)",
    "absent_player_world": "Unicorn: 3 валидные поломки оплаты/допуска постройки; 14×800h настоящих шагов, исходы ИИ игрока с замком и без; [test_absent_player_world](../tests/test_absent_player_world.py)",
    "hermit_turn": "Unicorn: 3 валидные поломки 209B0 (приказ отшельника, частота и отбор зверей), 640 ходов карты 4, у каждой свои ходы; [test_hermit_turn](../tests/test_hermit_turn.py)",
    "worker_squad_world": "Unicorn: 3 валидные поломки рубки/раздачи шахты; 8×300 шагов мира, настоящие WRK и приёмники; [test_worker_squad_world](../tests/test_worker_squad_world.py)",
    "player_away_ai": "Unicorn: 3 валидные поломки назначения характера; 6 реальных состояний и 800h шагов на карте; [test_player_away_ai](../tests/test_player_away_ai.py)",

    "pit_place": "Unicorn: 4 поломки DE0C (третья плоскость, оба сравнения свойства, шаг строки), 600 мест; [test_worker_pit](../tests/test_worker_pit.py)",
    "start_phantom": "Unicorn: 3 валидные поломки появления/жизни/частоты; 6×300 обновлений карты 1, реальные службы; [test_start_phantom](../tests/test_start_phantom.py)",
    "mutiny": "Unicorn: 3 валидные поломки 117C5/116BA (половина запасов, цена бойца, сила нового поселения); 20 мятежей на картах 1–10; [test_mutiny](../tests/test_mutiny.py)",
    "turn_order": "Unicorn: 2 валидные поломки (условие 1E877, регистр CH в 1EB11); 10 карт × 2112 шагов D3E5/1E7EA; [test_turn_order](../tests/test_turn_order.py)",
    "build_events": "Unicorn: 2 валидные поломки AFDB (вызов A6AE убран, вид события 2 вместо 1); 3×1020 обновлений карты 1; [test_build_events](../tests/test_build_events.py)",
    "hermit_things": "Unicorn: 2 валидные поломки (загрузка копирует одну вещь вместо 20, поиск 11BE0 ничего не находит); 14 сцен по 300 шагов; [test_hermit_things](../tests/test_hermit_things.py)",
    "world_sounds": "Unicorn: 3 валидные поломки (клетка звука эффекта A48F и объекта A42A со сдвигом 4, время отхода 1F733 на каждом шаге); карты 1–10 по 15000 обновлений; [test_world_sounds](../tests/test_world_sounds.py)",
    "ai_maps": "Unicorn: 2 валидные поломки (туман не открывается в конце шага 72B3 и на первом ходу 81D9); карты 1–10 по 15000 обновлений; [test_ai_maps](../tests/test_ai_maps.py)",
    "credits_play": "Unicorn: 3 валидные поломки (шаг кнопки 1C67F, задержка стрелки 1C7E9, шаг ролика 1CAA7); 60 случайных прогонов экрана «От авторов»; [test_credits_play](../tests/test_credits_play.py)",
    "player_maps": "Unicorn: 2 валидные поломки (ссылка на павшую цель остаётся 436E, здоровье 912E не убывает); карты 1–10 с войском игрока, до 9000 обновлений; [test_player_maps](../tests/test_player_maps.py)",
    "siege": "Unicorn: 2 валидные поломки (порог бегства 916C, запись CD6A за лабораторией убрана); 12 сцен до 3000 шагов карт 2, 7 и 9; [test_siege](../tests/test_siege.py)",
    "voice_phase": "Unicorn: 3 валидные поломки A444 (расстояние, часы, проверка BL), 300 обновлений карты 1; [test_voice_phase](../tests/test_voice_phase.py)",
    "campaign_time": "Unicorn: 3 валидные поломки фазы/разрядности/первых шагов; 30 случаев настоящей загрузки и 11087; [test_campaign_time](../tests/test_campaign_time.py)",
    "template_pointer": "Unicorn: 3 поломки шага DAT и полей DL/DH, 96 загрузок / 11712 приказов; [test_template_pointer](../tests/test_template_pointer.py)",
    "campaign_map_input": "Unicorn: 3 поломки кнопок/закрытия, реальные косвенные вызовы и 96 кадров; [test_campaign_map_input](../tests/test_campaign_map_input.py)",
    "campaign_revisit": "Unicorn: 3 поломки записи/чтения трёх карт и снимка региона; [test_campaign_revisit](../tests/test_campaign_revisit.py)",
    "campaign_endings": "Unicorn: 6 поломок условий кампании, 135 региональных / 216 лидерских / 144 выходных случаев; [test_campaign_endings](../tests/test_campaign_endings.py)",
    "campaign_mission_areas": "Unicorn: пропуск 26C6 ломает все 12 миссий; [test_campaign_mission_areas_unicorn](../tests/test_campaign_mission_areas_unicorn.py)",
    "missing_pool_effects": "Unicorn: испорченный WRK и отключённое порождение потомка; [test_missing_pool_effects_oracles](../tests/test_missing_pool_effects_oracles.py)",
    "map_events": "Unicorn: 6 поломок трёх сценарных объектов, 48 случаев / 1536 снимков; [test_map_events_oracle](../tests/test_map_events_oracle.py)",
    "contact_queue": "Unicorn: 4 поломки очереди контактов/истечения, 384 последовательности; [test_contact_queue](../tests/test_contact_queue.py)",
    "horde_ore_depletion": "Unicorn: 6 поломок 8F70/истощения, 6×300 тактов; [test_horde_ore_depletion](../tests/test_horde_ore_depletion.py)",
    "wrk_dispatch_tails": "Unicorn: FS→DS и E9→F1 в десяти WRK-хвостах, 1280 входов; [test_wrk_dispatch_tails](../tests/test_wrk_dispatch_tails.py)",
    "wrk_tail_calls": "Unicorn: FS→DS и E9→F1 в трёх WRK-хвостах, 384 входа; [test_wrk_tail_calls](../tests/test_wrk_tail_calls.py)",
    "horde_ore_cycle": "Unicorn: 6 поломок рудного цикла C1C/86B6, 12×240 тактов; [test_horde_ore_cycle](../tests/test_horde_ore_cycle.py)",
    "capture_cursor": "Unicorn: 8 поломок диапазонов, привязок и классификации цели; [test_capture_cursor](../tests/test_capture_cursor.py)",
    "carrier_prologue": "Unicorn: 16 поломок четырёх WRK-прологов/возвратов; [test_carrier_prologue](../tests/test_carrier_prologue.py)",
    "leader_buildcheck": "Unicorn: 10 поломок AF07 и DAT замка; [test_leader_buildcheck](../tests/test_leader_buildcheck.py)",
    "order_capture": "Unicorn: 8 поломок 1FB9C/20232 и одиночного приказа; [test_order_capture](../tests/test_order_capture.py)",
    "new_unit_facing": "Unicorn: 5 поломок A758, A97D, 894B и AE3A; [test_new_unit_facing](../tests/test_new_unit_facing.py)",
    "phantom_appearance": "Unicorn: 6 поломок AE3A на двух настоящих шаблонах; [test_phantom_appearance](../tests/test_phantom_appearance.py)",
    "building_calls": "Unicorn B343, обнуление маски DAT+40 при смене владельца",
    "c27_digits": "LE:1 XOR 1 в 14AB, 1547, 14F7, 1596",
    "c27_watcom_banner": "LE:1 XOR 1 в 1CD, 1CE, 242, 246",
    "campaign_audio": "Unicorn 1CC0C, EBX=2 при вызове микшера",
    "campaign_window_assets": "Unicorn 19481, шаг 639 вместо 640",
    "cfac_calls": "Unicorn ARMY__00.WRK+8C5 03 → 00 (AX=0)",
    "entry_padding": "LE:1 XOR 1 в каждом байте заполнения и по краям пяти диапазонов",
    "extended_flags": "Unicorn ADC AL,BL → ADD AL,BL, меняется только хеш ADC",
    "fog_pass": "Unicorn 9F5A, маска чётности 1 → 0",
    "group_panel": "Копия C# в отдельном каталоге, изменение первого байта каждого из двух шаблонов",
    "le_data": "LE:1 XOR 1 в каждом байте девяти диапазонов данных",
    "menu_cycle": "Unicorn 18C94, фаза 0 → 2",
    "participant_capacity": "Unicorn 2E4C, FAE8, FDBE (участники, сохранение, загрузка)",
    "pixel_shuffles": "Unicorn 16A91, DL → DH, меняется только 16A8E",
    "route_reachability": "LE:1 7971, смещение перехода обнулено",
    "scenario_tail": "Unicorn 2E36, чтение 1025 вместо 1024",
    "screen_exit": "Unicorn 32F9, AL=1 при вызове 11460",
    "snapshot_route": "Unicorn 7459, сдвиг 5 → 6, синтетический снимок 8×8",
    "transition_screens": "Unicorn 1C4CB, палитра экрана 13 на экране 9",
    "unit_actions": "Unicorn 8E3F, маска 0F → 00 (единственный вход f8e3c)",
    "work_358": "Unicorn 11221, смещение кадра 2 → 4 при событии 3 (только виджеты)",
}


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
        fixture_name = {'map_events': 'map-events-oracle', 'block16': 'block16-pixel-dispatch', 'fog_minimap': 'fog-minimap-native',
                        'hermit': 'onis', 'object_scripts': 'obj-rockfall'}.get(name, name.replace('_', '-'))
        direct = tests[fixture_name+'.json']
        found = direct or mapped[path.relative_to(ROOT).as_posix()]
        state = 'открыто'
        if name in OPERANDS:
            a, old, new = OPERANDS[name]
            state = f'Unicorn {a:X}, {old:02X} → {new:02X}'
            if name == "block16_row_step":
                state += " и 17783 (direct)"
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
        elif name in OTHER_CHECKS:
            state = OTHER_CHECKS[name]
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
             'Для 18659 и 73F5 замены операндов входят в генераторы. В таблице достаточна одна обнаруженная поломка на генератор. Отдельная проверка повтора C# отмечена там, где изменялся его вход.', '',
             'Для отметок C# [скрипт](../tools/replay_mutations.py) сначала запускает штатные методы сравнения с исходными данными. '
             'Затем во временном проекте он меняет один бит выбранного входа в указанной части выборки или во всех сценариях, если ограничение не задано. '
             'Эталонные хэши остаются прежними. Учитывается только отказ TestRunner.Check. '
             'Проверка измеряет чувствительность набора в целом. Она не утверждает, что каждый сценарий зависит от этого бита.', '',
             'После сборки и импорта проекта выполнить `python tools/replay_mutations.py --godot /путь/к/godot`.', '',
             'Для C144/C145/C147 выполнить `python tools/world_fixture_mutations.py /путь/к/godot --project /путь/к/собранному/проекту`. '
             'Четыре эталона сначала обязаны пройти. Затем меняется одно ожидаемое поле и требуется отказ именно соответствующего сравнения. '
             'Это проверка чувствительности потребителя C#, а не поломка машинного кода оригинала.', '',
             'Повторить инвентаризацию через `python tools/sabotage_audit.py > docs/sabotage-audit.md`.', '',
             'Дополнительный сценарный генератор C112 вне инвентаря `verify_*.py`: '
             '[make_player_group_oracle](../tools/make_player_group_oracle.py), '
             '[PlayerGroupOracleChecks](../tests/PlayerGroupOracleChecks.cs), '
             '[три валидные поломки / 144 снимка](../tests/test_player_group_oracle.py).', '',
             'Дополнительный генератор C121 вне инвентаря `verify_*.py`: '
             '[campaign_start_oracle](../tools/campaign_start_oracle.py), '
             '[CampaignStartChecks](../tests/CampaignStartChecks.cs), '
             '[две валидные поломки](../tests/test_campaign_start.py).', '',
             'Дополнительный сценарный генератор C115 вне инвентаря `verify_*.py`: '
             '[make_container_world_oracle](../tools/make_container_world_oracle.py), '
             '[ContainerWorldChecks](../tests/ContainerWorldChecks.cs), '
             '[три валидные поломки / 900 кадров](../tests/test_container_world.py).', '',
             '| Генератор | Связанный тест C# | Проверка |', '|---|---|---|']
    for path, cases, state in rows:
        links = ', '.join(f'[{p.stem}](../{p.as_posix()})' for p in cases)
        lines.append(f'| [{path.stem}](../tools/{path.name}) | {links or "—"} | {state} |')
    return '\n'.join(lines)


if __name__ == '__main__':
    print(render())
