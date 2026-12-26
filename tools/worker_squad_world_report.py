"""Reproduce C128 evidence from frozen native and production captures."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ["worker0", "worker1", "worker2", "worker3", "castle", "mill", "mine"]


def cargo_events(row, worker):
    previous = bytes.fromhex(row["loaded"]["workers"][worker])[49]
    events = []
    for step, frame in enumerate(row["frames"], 1):
        cargo = bytes.fromhex(frame["workers"][worker])[49]
        if cargo != previous:
            events.append(f"{step}:{previous}→{cargo}")
        previous = cargo
    return ", ".join(events) or "—"


def normalized(raw, references, squad=False):
    raw = bytearray.fromhex(raw)
    offset = 15 if squad else 28
    ref = int.from_bytes(raw[offset : offset + 4], "little")
    target = "—" if ref == 0 else dict(zip(references, LABELS)).get(ref, "external:" + str(ref))
    raw[offset : offset + 4] = bytes(4)
    if not squad:
        raw[16:20] = bytes(4)  # the chain gap/stride
        raw[40:44] = bytes(4)  # the route address
    return bytes(raw), target


def first_difference(native, port, key):
    for step, (n, p) in enumerate(zip(native["frames"], port["frames"]), 1):
        if key == "squad":
            a, at = normalized(n[key], native["references"], True)
            b, bt = normalized(p[key], port["references"], True)
            if a != b:
                offset = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
                return f"{step}; +{offset:02X}: {a[offset]:02X}/{b[offset]:02X}"
            if at != bt:
                return f"{step}; target {at}/{bt}"
        elif key == "workers":
            for worker, (nr, pr) in enumerate(zip(n[key], p[key])):
                a, at = normalized(nr, native["references"])
                b, bt = normalized(pr, port["references"])
                if a != b:
                    offset = next(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
                    return f"{step}; worker{worker} +{offset:02X}: {a[offset]:02X}/{b[offset]:02X}"
                if at != bt:
                    return f"{step}; worker{worker} target {at}/{bt}"
        elif n[key] != p[key]:
            return str(step)
    return "—"


def render(native, production, worker_body):
    ports = {(r["army"], r["job"], r["stress"]): r for r in production["rows"]}
    rows = native["rows"]
    assert len(rows) == len(ports) == 8
    out = [
        "# C128: отряды рабочих на 300 шагах мира",
        "",
        "Нативный хост C120/C123 загружает настоящие LE:1–3/FS, карту 1, DAT и WRK. Затем задаётся синтетическая рабочая площадка: вся карта — ровная земля, лес 44..47 × 44..47, замок (40,36), лесопилка (40,40), шахта (40,47) с запасом 8192, четыре рабочих. Исходные объекты сценария сохранены. Новые объекты создаёт настоящая A758, одного рабочего загружает настоящий WRK AH=7. Войны отключены, туман открыт. Приказ — настоящая 1F62B или 1F71A; после него исполняются 300 вызовов 11087(EAX=1), без заглушек игровых служб, маршрутов, WRK, приёмки и передачи груза.",
        "",
        "ARMY__01 использует рабочих 15/16/17 и свою лесопилку 13; ARMY__02 — 10/11/8 и лесопилку 4. Шахта 6 и замок 2 — ARMY__02 в обоих случаях. Это проверяет оба WRK рабочих, а не утверждает наличие у орды отдельного скрипта шахты. В timber начальные клетки рабочих: (42,42), (40,42), (43,42), (42,43); в ore: (40,48), (40,38), (41,48), (42,48). Второй рабочий начинает с древесиной 3 / золотом 1, остальные пустые.",
        "",
        "Стрессовый вариант перед шагом 161 заменяет лес землёй; для ore также обнуляет запас шахты. Перед шагом 225 у двух последних рабочих обнуляется здоровье. Это явно заданные входные воздействия, не восстановленные причины вырубки или боевой урон. Последующее поведение, отрицательное здоровье, команды и перепись отряда вычисляет оригинал. 300 шагов дают 150 обходов объектов; это не 300 обновлений или секунд.",
        "",
        "## Исходы оригинала",
        "",
        "События груза: шаг:старый→новый; 0 — пустой, 1 — золото, 3 — древесина. Рабочий 1 начинает загруженным, поэтому его 3→0/1→0 — естественная разгрузка; у остальных 0→1 — настоящая выдача шахтой.",
        "",
        "| WRK | Задание | Стресс | Рабочий 0 | Рабочий 1 | Рабочий 2 | Рабочий 3 | Руды осталось | Численность / стадия в конце |",
        "|---|---|---|---|---|---|---|---:|---|",
    ]
    for r in rows:
        end = r["frames"][-1]
        stock = int.from_bytes(bytes.fromhex(end["receivers"][2])[36:40], "little")
        squad = bytes.fromhex(end["squad"])
        out.append(
            f"| {r['army']} | {r['job']} | {'да' if r['stress'] else 'нет'} | "
            + " | ".join(cargo_events(r, i) for i in range(4))
            + f" | {stock} | {int.from_bytes(squad[34:38], 'little')} / {squad[5]} |"
        )
    out += [
        "",
        "За этот горизонт пустые дровосеки ещё не набирают полный новый груз: наблюдается раздача деревьев и рубка, а разгрузка проверяется на изначально загруженном рабочем. В ore без стресса шахта отдаёт 300 единиц (8192→7892). Исчерпание леса не означает немедленного распуска: в этой выборке отряд timber остаётся в стадии 2, пока занятые/умирающие записи ещё проходят свой цикл. Это наблюдённый результат, не правило, выведенное для любых состояний.",
        "",
        "## Сверка C#",
        "",
        "`worker-squad-world` повторяет 1ED26 + 1F078 через OriginalAiSquadSteps, OriginalAiSquadStates и OriginalAiWorkers на 2400 естественных входах. Сверяются весь блок 1A35h, все записи цепочки владельца и оба индекса RNG. Входы между вызовами берутся из нативного мира: это независимая сверка композиции отрядов, а не закрытый C#-прогон WRK. Alarm в изолированном мире не находит врага: hostile masks равны нулю, C# Occupant возвращает 0; остальные методы отряда и поиск деревьев/приёмника работают в перенесённом коде.",
        "",
        f"`worker-squad-world-scene` запускает рабочие WRK порта вместе с обычным миром на игровом коде main **{production['game_commit']}**. Площадка и начальные 52h/54h записи те же; адрес маршрута сохраняется локальным, ссылки заменены ID акторов. Все дальнейшие шаги, движение, действия рабочих, шахта, приёмники и ИИ исполняются портом. Начальные RNG и ресурсы взяты из оригинала; перед шагами ресурсы явно установлены через тестовый SetResources (в том числе металл 0). Это контролируемые входы, не проверка создания замка и его кошелька. Подключённые NPC и прочие подсистемы могут расходовать RNG иначе; поздние расхождения не приписываются одной функции без локализации.",
        "",
        "Ниже первые различия: шаг; смещение; оригинал/порт. В сравнении рабочих исключены только адрес маршрута +28..2B и шаг цепочки +10..13. Ссылки +1C рабочих / +0F отряда сравниваются по роли; остальные байты не маскируются. Результаты времени и RNG также сверяются. Диагностический режим не выдаёт свои PASS за тождество оригиналу.",
        "",
        "| WRK | Задание | Стресс | Отряд | Рабочие | RNG | Время |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        p = ports[(r["army"], r["job"], r["stress"])]
        assert len(r["frames"]) == len(p["frames"]) == 300
        out.append(
            f"| {r['army']} | {r['job']} | {'да' if r['stress'] else 'нет'} | "
            + " | ".join(first_difference(r, p, k) for k in ("squad", "workers", "rng", "time"))
            + " |"
        )
    out += [
        "",
        "Конечные выдачи и разгрузка в производственном мире (оригинал / порт):",
        "",
        "| WRK | Задание | Стресс | Груз рабочего 1: события | Запас шахты |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        p = ports[(r["army"], r["job"], r["stress"])]
        stock = lambda v: int.from_bytes(bytes.fromhex(v["frames"][-1]["receivers"][2])[36:40], "little")
        out.append(
            f"| {r['army']} | {r['job']} | {'да' if r['stress'] else 'нет'} | {cargo_events(r, 1)} / {cargo_events(p, 1)} | {stock(r)} / {stock(p)} |"
        )
    out += [
        "",
        "## Дополнительный повтор WRK на входах порта",
        "",
        "`C128_SOAK=1` использует существующий SoakDump Claude только для четырёх обычных вариантов. Начальный снимок берётся после шага 1; затем 149 обходов соответствуют шагам 3..299. В отдельном callback записываются приказы непосредственно перед ходом рабочего, потому что снимок после обхода может уже не содержать бит запроса. С включённой записью и без неё все 2400 основных снимков совпали.",
        "",
        "`compare_worker_squad_wrk.py` использует неизменённый compare_soak_with_original.py из main 5b6946fc: одинаковые память объектов, план, маршруты и RNG перед каждым объектом. Дополнительно подаются только внешние записи приказа: старшие биты +14, точка +22/+23 для 48h, дерево +32/+33 для 58h, ссылка на шахту +1C для пустого рудокопа. Фаза +15, положение, движение, здоровье, груз и случайный счётчик из результата порта не копируются. Приёмник загруженного рабочего выбирает оригинал самостоятельно.",
        "",
        "Это сверка полей FIELDS+MORE штатного инструмента, не всей записи WRK побайтово. ИИ/контакты/лагеря/генераторы птиц не исполняются; 813E заглушена, у A758 изменено размещение в пуле. Эффекты 9727/96CD и CFAC исполняются. Полный перечень границ — в заголовке существующего инструмента. Нативный хост основной проверки C128 этих заглушек/патчей не имеет.",
        "",
        "Таблица: номер обхода с нуля и поле первого различия у рабочих 0..3. «—» означает отсутствие различий по проверяемым полям на 149 обходах; события RNG показывают отличие количества случайных байтов, использованных данным рабочим, после подачи того же начального индекса.",
        "",
        "| WRK | Задание | Рабочий 0 | Рабочий 1 | Рабочий 2 | Рабочий 3 | Внешних приказов | Отличий RNG рабочих |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for r in worker_body["rows"]:

        def label(w):
            if w["first"] is None:
                return "—"
            n, field, original, port = w["first"]
            return f"{n}: {field} ({original}/{port})"

        out.append(
            f"| {r['army']} | {r['job']} | "
            + " | ".join(label(w) for w in r["workers"])
            + f" | {r['pre_commands']} | {sum(len(w['rng_differences']) for w in r['workers'])} |"
        )
    out += [
        "",
        "У обоих WRK timber первый общий ориентир — обход 20 (шаг мира 43): оригинал заканчивает состояние +14 до 0, порт ещё в 1. Это остаётся при одинаковом RNG каждого рабочего и поданных приказах. Проверять завершение движения/8273 и привязку маршрута в OriginalBrainUpdate; расхождение самой привязки маршрутов в диагностическом мосте также не исключено. ARMY__02 ore, рабочий 2 совпал по проверенным полям на всех 149 обходах. Остальные различия перечислены, а не объявлены доказанными ошибками одной функции.",
        "",
    ]
    out += [
        "",
        "## Что проверить Claude",
        "",
        "Сначала локализовать общий RNG: на WRK 1 первый индекс расходится на шаге 3 (84/85), на WRK 2 — на шаге 13 (170/169), раньше первого различия рабочих. До этого начальные записи и индексы совпадают. Только после выравнивания внешних служб оценивать TickPlayerSquads / RecordWorkerStep / OriginalBrainUpdate и порядок ObjectPass–WorldStep. Изолированная композиция отрядов совпала на всех 2400 входах; различие полного мира само по себе не доказывает ошибку именно в OriginalAiWorkers. Оракул отрядов проверяет только свою композицию; равенство полного производственного мира должно оцениваться отдельно. Файлы игры, защищённые классы ИИ и приказы игрока в C128 не редактировались.",
        "",
        "## Воспроизведение и границы",
        "",
        "- `python tools/verify_worker_squad_world.py --game <game> --fixture tests/fixtures/worker-squad-world.json`",
        "- `python -m unittest test_worker_squad_world` с `PYTHONPATH=tools:tests`, `NORTHWIND_GAME` и Unicorn; три валидные мутации LE:1: 1F5B7 58→50 (рубка), 1F6CD 08→07 (пустой рабочий у шахты), 1F670 1F→0F (период раздачи рудных заданий). Каждая исполняет 300 шагов до чистого возврата.",
        "- Godot .NET: `tests/TestRunner.tscn -- worker-squad-world` и `-- worker-squad-world-scene`; второй пишет `build/worker-squad-world-scene.json`. Замороженная копия — `tests/fixtures/worker-squad-world-scene.json`.",
        "- Для повтора WRK: `C128_SOAK=1` у режима `worker-squad-world-scene`, затем `python tools/compare_worker_squad_wrk.py --game <game> --check`. Локальные build/c128-wrk-*.json не коммитятся; в worker-squad-wrk.json только их SHA и результаты.",
        "- `python tools/worker_squad_world_report.py --check` проверяет этот отчёт по двум замороженным фикстурам; `--write` пересобирает.",
        "",
        "Граф построен перед исследованием: build/c128-call-graph.md, четыре корня / 14 внешних процедур, все уже помечены перенесёнными; повторного переноса и повышения процентов нет. В Git только синтетические состояния и контрольные суммы, без байтов EXE/DAT/WRK или распечаток. Кампания целиком и скорость в секундах этой проверкой не оцениваются.",
        "",
    ]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    native = json.loads((ROOT / "tests/fixtures/worker-squad-world.json").read_text())
    production = json.loads((ROOT / "tests/fixtures/worker-squad-world-scene.json").read_text())
    worker_body = json.loads((ROOT / "tests/fixtures/worker-squad-wrk.json").read_text())
    text = render(native, production, worker_body)
    target = ROOT / "docs/worker-squad-world.md"
    if args.write:
        target.write_text(text)
    elif args.check:
        assert target.read_text() == text, "C128 report is stale"
    else:
        print(text, end="")
