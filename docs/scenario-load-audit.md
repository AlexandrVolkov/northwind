# Аудит загрузки сценариев схватки (G1)

Отчёт сгенерирован автоматически командой `python3 tools/scenario_load_audit.py --write`.
Пообъектная таблица по всем объектам доступна через `python3 tools/scenario_load_audit.py --objects`.

## Итог

- Проверено карт: 12 (карта 01 в `assets/imported/scenario.json` и карты в `assets/imported/maps/*/scenario.json`).
- Всего объектов в сценариях: 2002 (загружено: 1994).
- **не загружено: 8 объектов, 6 шаблонов**.
  - `слот не грузится`: 3 объектов, 2 шаблонов.
  - `шаблон не известен схватке`: 5 объектов, 4 шаблонов.

> Примечание: `Skirmish.BuildObjectPool` (`scripts/Skirmish.cs:353-380`) помещает все записи сценария в пассивный пул адресов `ObjectPool`, а `OriginalOccupancySnapshot.Build` (`scripts/Skirmish.cs:388`) строит начальную занятость клеток. Данный аудит проверяет **игровые загрузчики**, создающие активные сущности (`Actors`, `_camps`, `_fauna`, `_birds`, `_generators`, `_ravenGenerators`, `_scenery`, `_pits`, `_rockfalls`).

## Правила загрузки (из кода C#)

### Выбор слотов

- `SkirmishMain.Restart`: scripts/SkirmishMain.cs:215-225 — PlayerSlot=0, EnemySlot=3 (data/skirmish.json), HordeSlot=4, Fauna=true, Pits=true, RivalSlot=(map==1 ? 1 : ScenarioRivalSlot).
- `Skirmish.InitializeDiplomacy`: scripts/Skirmish.cs:678-679 — _lastSlot = Math.Max(8, scenario.SlotCount) - 1.
- `Skirmish.ScenarioRivalSlot`: scripts/SkirmishRival.cs:13-21 — первый слот с ARMY__02.DAT, кроме Player, Enemy, Horde, 6, 7 и (_lastSlot > 7 ? _lastSlot).
- `Skirmish.IsFaunaSlot`: scripts/SkirmishFauna.cs:14 — slot is 6 or 7 || (_lastSlot > 7 && slot == _lastSlot).
- `Skirmish.IsMapObjectSlot`: scripts/SkirmishFauna.cs:18 — IsFaunaSlot(slot) || (HordeSlot >= 0 && slot == HordeSlot).
- `Skirmish.IsSettlementSlot`: scripts/SkirmishFauna.cs:20 — PlayerSlot, EnemySlot или (ScenarioRival && RivalSlot).

### Загрузчики объектов

| Правило | Источник в коде | Что загружает |
| --- | --- | --- |
| `settlement-actors` | `scripts/Skirmish.cs:395-408 (Skirmish ctor); scripts/SkirmishRival.cs:13-21 (HasSettlement, ScenarioRivalSlot); scripts/SkirmishHorde.cs:22-28 (SpecOf)` | Слоты PlayerSlot (0), EnemySlot (3), ScenarioRivalSlot (если HasSettlement) и HordeSlot (4): для Player/Enemy — имена из data/skirmish.json units; для ScenarioRival — ARMY__02.DAT с именем из units; для HordeSlot — любой ARMY__01.DAT (SpecOf) или ARMY__02.DAT с именем из units. |
| `horde-camps` | `scripts/SkirmishHorde.cs:30-38 (InitializeHorde)` | Слот HordeSlot (4): ARMY__00.DAT с именем «Лагерь» → _camps. |
| `fauna-animals` | `scripts/SkirmishFauna.cs:14-34 (IsFaunaSlot, InitializeFauna); scripts/Skirmish.cs:678-679 (_lastSlot)` | Слоты IsFaunaSlot (6, 7 и последний слот при slot_count > 8): ARMY__05.DAT шаблоны 2, 3, 4 → Actors/_fauna. |
| `fauna-birds` | `scripts/SkirmishBirds.cs:27-34 (InitializeBirds); scripts/SkirmishFauna.cs:14 (IsFaunaSlot)` | Слоты IsFaunaSlot: ARMY__05.DAT шаблоны 0 (птица → Actors/_birds) и 1 (генератор → _generators). |
| `ravens` | `scripts/SkirmishBirds.cs:35-39 (InitializeBirds); scripts/SkirmishFauna.cs:18-20 (IsMapObjectSlot, IsSettlementSlot)` | Слоты IsMapObjectSlot (IsFaunaSlot + HordeSlot) и IsSettlementSlot (Player, Enemy, ScenarioRival): ARMY__03.DAT шаблоны 8 (ворон) и 28 (генератор). |
| `scenery-and-mages` | `scripts/SkirmishScenery.cs:9-14,26-42 (SceneryTemplates, InitializeScenery); scripts/SkirmishFauna.cs:14 (IsFaunaSlot)` | Слоты IsFaunaSlot: шаблоны SceneryTemplates (ARMY__03: 1,4,5,7,9..11,13..21,24..27,29,30,33; ARMY__00: 29). Слот HordeSlot: ARMY__03 шаблоны 0, 22, 23 (маги орды). |
| `pits` | `scripts/SkirmishPits.cs:16-28 (InitializePits)` | Слоты 6, 7 и HordeSlot (4) (без _lastSlot > 7): ARMY__03.DAT шаблоны 12 и 31 → _pits. |
| `rockfalls` | `scripts/SkirmishRockfall.cs:17-29 (InitializeRockfalls)` | Только слоты 6 и 7 (без _lastSlot > 7 и без HordeSlot): ARMY__03.DAT шаблоны 2, 4, 5, 7, 27, 29, 34, 36 → _rockfalls. |

## Таблица по картам

| Карта | Файл | Слотов | `RivalSlot` (`ScenarioRival`) | `_lastSlot` | Всего | Загружено | Не загружено |
| ---: | --- | ---: | --- | ---: | ---: | ---: | ---: |
| 01 | `assets/imported/scenario.json` | 8 | 1 (нет) | 7 | 80 | 79 | 1 |
| 02 | `assets/imported/maps/02/scenario.json` | 8 | 5 (да) | 7 | 246 | 245 | 1 |
| 03 | `assets/imported/maps/03/scenario.json` | 8 | — | 7 | 449 | 449 | 0 |
| 04 | `assets/imported/maps/04/scenario.json` | 8 | — | 7 | 131 | 130 | 1 |
| 05 | `assets/imported/maps/05/scenario.json` | 9 | 5 (да) | 8 | 282 | 281 | 1 |
| 06 | `assets/imported/maps/06/scenario.json` | 8 | — | 7 | 243 | 242 | 1 |
| 07 | `assets/imported/maps/07/scenario.json` | 8 | 1 (да) | 7 | 76 | 76 | 0 |
| 08 | `assets/imported/maps/08/scenario.json` | 8 | 5 (да) | 7 | 314 | 314 | 0 |
| 09 | `assets/imported/maps/09/scenario.json` | 8 | 2 (да) | 7 | 82 | 82 | 0 |
| 10 | `assets/imported/maps/10/scenario.json` | 8 | — | 7 | 36 | 34 | 2 |
| 21 | `assets/imported/maps/21/scenario.json` | 8 | — | 7 | 12 | 12 | 0 |
| 22 | `assets/imported/maps/22/scenario.json` | 8 | 5 (да) | 7 | 51 | 50 | 1 |

## Незагруженные объекты по причинам

### слот не грузится (3 объектов, 2 шаблонов)

| Карта | Слот (лидер) | Файл армии | Шаблон | Владелец (+3) | Координаты (x, y) | Пояснение |
| ---: | --- | --- | --- | ---: | --- | --- |
| 02 | 6 (Кочет) | `ARMY__01.DAT` | `20` (Закованный воин) | 6 | (3056, 1680) | шаблон поддерживается только в settlement-actors (HordeSlot); в слоте 6 не грузится |
| 06 | 6 (Гарик) | `ARMY__01.DAT` | `21` (Тюрьма) | 6 | (2064, 944) | шаблон поддерживается только в settlement-actors (HordeSlot); в слоте 6 не грузится |
| 22 | 6 (Кочет) | `ARMY__01.DAT` | `20` (Закованный воин) | 6 | (3056, 1680) | шаблон поддерживается только в settlement-actors (HordeSlot); в слоте 6 не грузится |

### шаблон не известен схватке (5 объектов, 4 шаблонов)

| Карта | Слот (лидер) | Файл армии | Шаблон | Владелец (+3) | Координаты (x, y) | Пояснение |
| ---: | --- | --- | --- | ---: | --- | --- |
| 01 | 0 (Олег) | `ARMY__03.DAT` | `3` (Фантом) | 0 | (432, 944) | ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) |
| 04 | 6 (Мирон) | `ARMY__00.DAT` | `15` (Болезнь) | 6 | (4016, 3792) | ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) |
| 05 | 6 (Магус) | `ARMY__00.DAT` | `28` (Шар прозрения) | 6 | (2224, 2832) | ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) |
| 10 | 6 (Дракон) | `ARMY__00.DAT` | `24` (Выход) | 6 | (1040, 1232) | ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) |
| 10 | 6 (Дракон) | `ARMY__00.DAT` | `24` (Выход) | 6 | (592, 592) | ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) |

## Сводка по картам и слотам

| Карта | Слот (лидер) | Файл армии | Шаблон | Кол-во | Владелец (+3) | Статус | Загрузчики / причина |
| ---: | --- | --- | --- | ---: | --- | --- | --- |
| 01 | 0 (Олег) | `ARMY__02.DAT` | `0` (Ополченец) | 3 | 0 | да | `settlement-actors` |
| 01 | 0 (Олег) | `ARMY__02.DAT` | `1` (Лучник) | 1 | 0 | да | `settlement-actors` |
| 01 | 0 (Олег) | `ARMY__02.DAT` | `2` (Замок) | 1 | 0 | да | `settlement-actors` |
| 01 | 0 (Олег) | `ARMY__02.DAT` | `20` (Предводитель) | 1 | 0 | да | `settlement-actors` |
| 01 | 0 (Олег) | `ARMY__03.DAT` | `3` (Фантом) | 1 | 0 | **нет** | шаблон не известен схватке |
| 01 | 3 (Илья) | `ARMY__02.DAT` | `0` (Ополченец) | 3 | 3 | да | `settlement-actors` |
| 01 | 3 (Илья) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 01 | 3 (Илья) | `ARMY__02.DAT` | `9` (Ферма) | 1 | 3 | да | `settlement-actors` |
| 01 | 3 (Илья) | `ARMY__02.DAT` | `10` (Рабочий) | 1 | 3 | да | `settlement-actors` |
| 01 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 4 | 4 | да | `horde-camps` |
| 01 | 6 (Руфин) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `2` (Камнепад) | 1 | 6 | да | `rockfalls` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `9` (Сундук+сирен.) | 1 | 6 | да | `scenery-and-mages` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `12` (Яма-Ловушка) | 2 | 6 | да | `pits` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `13` (Руфин) | 1 | 6 | да | `scenery-and-mages` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `24` (Рукопись 1) | 1 | 6 | да | `scenery-and-mages` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 2 | 6 | да | `scenery-and-mages` |
| 01 | 6 (Руфин) | `ARMY__03.DAT` | `33` (Кувшин+фантом) | 1 | 6 | да | `scenery-and-mages` |
| 01 | 6 (Руфин) | `ARMY__05.DAT` | `4` (Волк) | 8 | 6 | да | `fauna-animals` |
| 01 | 7 | `ARMY__05.DAT` | `0` (Птица) | 1 | 7 | да | `fauna-birds` |
| 01 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 6 | 7 | да | `fauna-birds` |
| 01 | 7 | `ARMY__05.DAT` | `2` (Волк) | 31 | 7 | да | `fauna-animals` |
| 01 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 7 | 7 | да | `fauna-animals` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `0` (Ополченец) | 22 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `1` (Лучник) | 24 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `5` (Забор) | 79 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `9` (Ферма) | 13 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `13` (Башня) | 10 | 3 | да | `settlement-actors` |
| 02 | 3 (Сергей) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 02 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 5 | 4 | да | `horde-camps` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `0` (Ополченец) | 9 | 5 | да | `settlement-actors` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `1` (Лучник) | 11 | 5 | да | `settlement-actors` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `2` (Замок) | 1 | 5 | да | `settlement-actors` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 5 | да | `settlement-actors` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `9` (Ферма) | 8 | 5 | да | `settlement-actors` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `13` (Башня) | 6 | 5 | да | `settlement-actors` |
| 02 | 5 (Александр) | `ARMY__02.DAT` | `15` (Завод) | 1 | 5 | да | `settlement-actors` |
| 02 | 6 (Кочет) | `ARMY__01.DAT` | `20` (Закованный воин) | 1 | 6 | **нет** | слот не грузится |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `12` (Яма-Ловушка) | 2 | 6 | да | `pits` |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `21` (Кочет) | 1 | 6 | да | `scenery-and-mages` |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `28` (Генератор) | 2 | 6 | да | `ravens` |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `29` (Сундук+птицы) | 1 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 2 | 6 | да | `scenery-and-mages` |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `31` (Яма много.) | 9 | 6 | да | `pits` |
| 02 | 6 (Кочет) | `ARMY__03.DAT` | `33` (Кувшин+фантом) | 1 | 6 | да | `scenery-and-mages` |
| 02 | 6 (Кочет) | `ARMY__05.DAT` | `4` (Волк) | 7 | 6 | да | `fauna-animals` |
| 02 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 7 | 7 | да | `fauna-birds` |
| 02 | 7 | `ARMY__05.DAT` | `2` (Волк) | 14 | 7 | да | `fauna-animals` |
| 02 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 5 | 7 | да | `fauna-animals` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `1` (Лучник) | 9 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `4` (Лесопилка) | 2 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `5` (Забор) | 37 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `7` (Мост) | 12 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `9` (Ферма) | 11 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `13` (Башня) | 14 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `18` (Рыцарь) | 7 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `21` (Всадник) | 7 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `22` (Конюшня) | 1 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `23` (Мельница) | 2 | 3 | да | `settlement-actors` |
| 03 | 3 (Петр) | `ARMY__02.DAT` | `24` (Церковь) | 1 | 3 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 3 | 4 | да | `horde-camps` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `1` (Лучник) | 27 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `2` (Замок) | 1 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `3` (Казарма) | 1 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `4` (Ферма) | 7 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `5` (Мавр) | 10 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `6` (Завод) | 1 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `7` (Всадник) | 6 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `8` (Забор) | 98 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `9` (Мост) | 2 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `10` (Башня) | 44 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `12` (Поджигатель) | 12 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `13` (Лесопилка) | 1 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__01.DAT` | `15` (Рабочий) | 5 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__02.DAT` | `5` (Забор) | 53 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__02.DAT` | `14` (Ворота) | 4 | 4 | да | `settlement-actors` |
| 03 | 4 (Теймур) | `ARMY__03.DAT` | `22` (Фарих) | 1 | 4 | да | `scenery-and-mages` |
| 03 | 4 (Теймур) | `ARMY__03.DAT` | `23` (Закир) | 1 | 4 | да | `scenery-and-mages` |
| 03 | 4 (Теймур) | `ARMY__03.DAT` | `28` (Генератор) | 4 | 4 | да | `ravens` |
| 03 | 4 (Теймур) | `ARMY__03.DAT` | `31` (Яма много.) | 15 | 4 | да | `pits` |
| 03 | 6 (Злой Колдун) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 03 | 6 (Злой Колдун) | `ARMY__03.DAT` | `5` (Каменная стена) | 4 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 03 | 6 (Злой Колдун) | `ARMY__03.DAT` | `29` (Сундук+птицы) | 2 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 03 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 7 | 7 | да | `fauna-birds` |
| 03 | 7 | `ARMY__05.DAT` | `2` (Волк) | 26 | 7 | да | `fauna-animals` |
| 03 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 7 | 7 | да | `fauna-animals` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `0` (Ополченец) | 11 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `1` (Лучник) | 6 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `5` (Забор) | 26 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `9` (Ферма) | 8 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `13` (Башня) | 5 | 3 | да | `settlement-actors` |
| 04 | 3 (Кирилл) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 04 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 4 | 4 | да | `horde-camps` |
| 04 | 6 (Мирон) | `ARMY__00.DAT` | `15` (Болезнь) | 1 | 6 | **нет** | шаблон не известен схватке |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `2` (Камнепад) | 6 | 6 | да | `rockfalls` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `4` (Каменное лицо) | 2 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `8` (Ворон) | 3 | 6 | да | `ravens` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `16` (Мирон) | 1 | 6 | да | `scenery-and-mages` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `28` (Генератор) | 2 | 6 | да | `ravens` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `29` (Сундук+птицы) | 2 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 1 | 6 | да | `scenery-and-mages` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `31` (Яма много.) | 6 | 6 | да | `pits` |
| 04 | 6 (Мирон) | `ARMY__03.DAT` | `33` (Кувшин+фантом) | 1 | 6 | да | `scenery-and-mages` |
| 04 | 6 (Мирон) | `ARMY__05.DAT` | `4` (Волк) | 8 | 6 | да | `fauna-animals` |
| 04 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 5 | 7 | да | `fauna-birds` |
| 04 | 7 | `ARMY__05.DAT` | `2` (Волк) | 24 | 7 | да | `fauna-animals` |
| 04 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 5 | 7 | да | `fauna-animals` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `1` (Лучник) | 21 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `5` (Забор) | 86 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `9` (Ферма) | 13 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `13` (Башня) | 13 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `14` (Ворота) | 4 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `16` (Катапульта) | 3 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `18` (Рыцарь) | 11 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `21` (Всадник) | 6 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `22` (Конюшня) | 1 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `23` (Мельница) | 3 | 3 | да | `settlement-actors` |
| 05 | 3 (Дмитрий) | `ARMY__02.DAT` | `26` (Балиста) | 4 | 3 | да | `settlement-actors` |
| 05 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 7 | 4 | да | `horde-camps` |
| 05 | 4 (Теймур) | `ARMY__01.DAT` | `18` (Шатер) | 1 | 4 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `0` (Ополченец) | 16 | 5 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `1` (Лучник) | 8 | 5 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `2` (Замок) | 1 | 5 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 5 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 5 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `13` (Башня) | 6 | 5 | да | `settlement-actors` |
| 05 | 5 (Михаил) | `ARMY__02.DAT` | `15` (Завод) | 1 | 5 | да | `settlement-actors` |
| 05 | 6 (Магус) | `ARMY__00.DAT` | `28` (Шар прозрения) | 1 | 6 | **нет** | шаблон не известен схватке |
| 05 | 6 (Магус) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 05 | 6 (Магус) | `ARMY__03.DAT` | `2` (Камнепад) | 3 | 6 | да | `rockfalls` |
| 05 | 6 (Магус) | `ARMY__03.DAT` | `4` (Каменное лицо) | 2 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 05 | 6 (Магус) | `ARMY__03.DAT` | `7` (Живая елка) | 8 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 05 | 6 (Магус) | `ARMY__03.DAT` | `17` (Магус) | 1 | 6 | да | `scenery-and-mages` |
| 05 | 6 (Магус) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 1 | 6 | да | `scenery-and-mages` |
| 05 | 6 (Магус) | `ARMY__03.DAT` | `34` (Говорящее) | 1 | 6 | да | `rockfalls` |
| 05 | 6 (Магус) | `ARMY__05.DAT` | `0` (Птица) | 9 | 6 | да | `fauna-birds` |
| 05 | 6 (Магус) | `ARMY__05.DAT` | `1` (Генерат. птиц) | 1 | 6 | да | `fauna-birds` |
| 05 | 6 (Магус) | `ARMY__05.DAT` | `4` (Волк) | 13 | 6 | да | `fauna-animals` |
| 05 | 7 (Кевин) | `ARMY__03.DAT` | `18` (Кевин) | 1 | 7 | да | `scenery-and-mages` |
| 05 | 7 (Кевин) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 1 | 7 | да | `scenery-and-mages` |
| 05 | 8 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 5 | 8 | да | `fauna-birds` |
| 05 | 8 | `ARMY__05.DAT` | `2` (Волк) | 19 | 8 | да | `fauna-animals` |
| 05 | 8 | `ARMY__05.DAT` | `3` (Медведь) | 4 | 8 | да | `fauna-animals` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `1` (Лучник) | 9 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `5` (Забор) | 82 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `9` (Ферма) | 11 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `13` (Башня) | 15 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `14` (Ворота) | 2 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `16` (Катапульта) | 5 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `18` (Рыцарь) | 22 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `22` (Конюшня) | 1 | 3 | да | `settlement-actors` |
| 06 | 3 (Николай) | `ARMY__02.DAT` | `23` (Мельница) | 3 | 3 | да | `settlement-actors` |
| 06 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 4 | 4 | да | `horde-camps` |
| 06 | 6 (Гарик) | `ARMY__01.DAT` | `21` (Тюрьма) | 1 | 6 | **нет** | слот не грузится |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `2` (Камнепад) | 2 | 6 | да | `rockfalls` |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `5` (Каменная стена) | 6 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `19` (Гарик) | 1 | 6 | да | `scenery-and-mages` |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `28` (Генератор) | 2 | 6 | да | `ravens` |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `29` (Сундук+птицы) | 2 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 1 | 6 | да | `scenery-and-mages` |
| 06 | 6 (Гарик) | `ARMY__03.DAT` | `31` (Яма много.) | 17 | 6 | да | `pits` |
| 06 | 6 (Гарик) | `ARMY__05.DAT` | `4` (Волк) | 5 | 6 | да | `fauna-animals` |
| 06 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 7 | 7 | да | `fauna-birds` |
| 06 | 7 | `ARMY__05.DAT` | `2` (Волк) | 35 | 7 | да | `fauna-animals` |
| 06 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 6 | 7 | да | `fauna-animals` |
| 07 | 1 (Игорь) | `ARMY__02.DAT` | `0` (Ополченец) | 4 | 1 | да | `settlement-actors` |
| 07 | 1 (Игорь) | `ARMY__02.DAT` | `2` (Замок) | 1 | 1 | да | `settlement-actors` |
| 07 | 1 (Игорь) | `ARMY__02.DAT` | `9` (Ферма) | 2 | 1 | да | `settlement-actors` |
| 07 | 1 (Игорь) | `ARMY__02.DAT` | `20` (Предводитель) | 1 | 1 | да | `settlement-actors` |
| 07 | 3 (Иван) | `ARMY__02.DAT` | `0` (Ополченец) | 7 | 3 | да | `settlement-actors` |
| 07 | 3 (Иван) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 07 | 3 (Иван) | `ARMY__02.DAT` | `9` (Ферма) | 5 | 3 | да | `settlement-actors` |
| 07 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 3 | 4 | да | `horde-camps` |
| 07 | 6 (Ирвил) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `2` (Камнепад) | 1 | 6 | да | `rockfalls` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `8` (Ворон) | 1 | 6 | да | `ravens` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `11` (Сундук+шар) | 1 | 6 | да | `scenery-and-mages` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `15` (Ирвил) | 1 | 6 | да | `scenery-and-mages` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `25` (Рукопись 2) | 1 | 6 | да | `scenery-and-mages` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 1 | 6 | да | `scenery-and-mages` |
| 07 | 6 (Ирвил) | `ARMY__03.DAT` | `33` (Кувшин+фантом) | 1 | 6 | да | `scenery-and-mages` |
| 07 | 6 (Ирвил) | `ARMY__05.DAT` | `4` (Волк) | 8 | 6 | да | `fauna-animals` |
| 07 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 6 | 7 | да | `fauna-birds` |
| 07 | 7 | `ARMY__05.DAT` | `2` (Волк) | 23 | 7 | да | `fauna-animals` |
| 07 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 7 | 7 | да | `fauna-animals` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `0` (Ополченец) | 3 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `1` (Лучник) | 22 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `5` (Забор) | 122 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `9` (Ферма) | 12 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `12` (Лаборатория) | 1 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `13` (Башня) | 9 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `14` (Ворота) | 2 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `16` (Катапульта) | 9 | 3 | да | `settlement-actors` |
| 08 | 3 (Степан) | `ARMY__02.DAT` | `23` (Мельница) | 3 | 3 | да | `settlement-actors` |
| 08 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 5 | 4 | да | `horde-camps` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `0` (Ополченец) | 17 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `1` (Лучник) | 10 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `2` (Замок) | 1 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `12` (Лаборатория) | 1 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `13` (Башня) | 8 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `15` (Завод) | 1 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `18` (Рыцарь) | 6 | 5 | да | `settlement-actors` |
| 08 | 5 (Игнатий) | `ARMY__02.DAT` | `22` (Конюшня) | 1 | 5 | да | `settlement-actors` |
| 08 | 6 (Эфил) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `7` (Живая елка) | 8 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `8` (Ворон) | 6 | 6 | да | `ravens` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `20` (Эфил) | 1 | 6 | да | `scenery-and-mages` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `28` (Генератор) | 2 | 6 | да | `ravens` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `29` (Сундук+птицы) | 2 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 1 | 6 | да | `scenery-and-mages` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `31` (Яма много.) | 8 | 6 | да | `pits` |
| 08 | 6 (Эфил) | `ARMY__03.DAT` | `33` (Кувшин+фантом) | 1 | 6 | да | `scenery-and-mages` |
| 08 | 6 (Эфил) | `ARMY__05.DAT` | `4` (Волк) | 12 | 6 | да | `fauna-animals` |
| 08 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 6 | 7 | да | `fauna-birds` |
| 08 | 7 | `ARMY__05.DAT` | `2` (Волк) | 23 | 7 | да | `fauna-animals` |
| 08 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 5 | 7 | да | `fauna-animals` |
| 09 | 2 (Эйрик) | `ARMY__02.DAT` | `0` (Ополченец) | 2 | 2 | да | `settlement-actors` |
| 09 | 2 (Эйрик) | `ARMY__02.DAT` | `2` (Замок) | 1 | 2 | да | `settlement-actors` |
| 09 | 2 (Эйрик) | `ARMY__02.DAT` | `20` (Предводитель) | 1 | 2 | да | `settlement-actors` |
| 09 | 2 (Эйрик) | `ARMY__03.DAT` | `8` (Ворон) | 1 | 2 | да | `ravens` |
| 09 | 3 (Васил) | `ARMY__02.DAT` | `0` (Ополченец) | 8 | 3 | да | `settlement-actors` |
| 09 | 3 (Васил) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 09 | 3 (Васил) | `ARMY__02.DAT` | `6` (Шахта) | 1 | 3 | да | `settlement-actors` |
| 09 | 3 (Васил) | `ARMY__02.DAT` | `9` (Ферма) | 5 | 3 | да | `settlement-actors` |
| 09 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 3 | 4 | да | `horde-camps` |
| 09 | 6 (Онис) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `2` (Камнепад) | 1 | 6 | да | `rockfalls` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `5` (Каменная стена) | 6 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `10` (Cундук+розов.) | 1 | 6 | да | `scenery-and-mages` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `14` (Онис) | 1 | 6 | да | `scenery-and-mages` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `26` (Рукопись 3) | 1 | 6 | да | `scenery-and-mages` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `30` (Кувшин+золото) | 2 | 6 | да | `scenery-and-mages` |
| 09 | 6 (Онис) | `ARMY__03.DAT` | `33` (Кувшин+фантом) | 1 | 6 | да | `scenery-and-mages` |
| 09 | 6 (Онис) | `ARMY__05.DAT` | `4` (Волк) | 8 | 6 | да | `fauna-animals` |
| 09 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 8 | 7 | да | `fauna-birds` |
| 09 | 7 | `ARMY__05.DAT` | `2` (Волк) | 23 | 7 | да | `fauna-animals` |
| 09 | 7 | `ARMY__05.DAT` | `3` (Медведь) | 6 | 7 | да | `fauna-animals` |
| 10 | 6 (Дракон) | `ARMY__00.DAT` | `24` (Выход) | 2 | 6 | **нет** | шаблон не известен схватке |
| 10 | 6 (Дракон) | `ARMY__03.DAT` | `7` (Живая елка) | 11 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 10 | 6 (Дракон) | `ARMY__03.DAT` | `12` (Яма-Ловушка) | 21 | 6 | да | `pits` |
| 10 | 6 (Дракон) | `ARMY__03.DAT` | `27` (Дракон) | 1 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 10 | 6 (Дракон) | `ARMY__03.DAT` | `28` (Генератор) | 1 | 6 | да | `ravens` |
| 21 | 0 (Илья) | `ARMY__02.DAT` | `0` (Ополченец) | 3 | 0 | да | `settlement-actors` |
| 21 | 0 (Илья) | `ARMY__02.DAT` | `1` (Лучник) | 4 | 0 | да | `settlement-actors` |
| 21 | 0 (Илья) | `ARMY__02.DAT` | `2` (Замок) | 1 | 0 | да | `settlement-actors` |
| 21 | 0 (Илья) | `ARMY__02.DAT` | `20` (Предводитель) | 1 | 0 | да | `settlement-actors` |
| 21 | 6 (Руфин) | `ARMY__00.DAT` | `29` (Кувш. фантома) | 1 | 6 | да | `scenery-and-mages` |
| 21 | 6 (Руфин) | `ARMY__03.DAT` | `27` (Дракон) | 1 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 21 | 6 (Руфин) | `ARMY__03.DAT` | `29` (Сундук+птицы) | 1 | 6 | да | `scenery-and-mages`, `rockfalls` |
| 22 | 3 (Михаил) | `ARMY__02.DAT` | `0` (Ополченец) | 11 | 3 | да | `settlement-actors` |
| 22 | 3 (Михаил) | `ARMY__02.DAT` | `2` (Замок) | 1 | 3 | да | `settlement-actors` |
| 22 | 3 (Михаил) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 3 | да | `settlement-actors` |
| 22 | 3 (Михаил) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 3 | да | `settlement-actors` |
| 22 | 3 (Михаил) | `ARMY__02.DAT` | `9` (Ферма) | 5 | 3 | да | `settlement-actors` |
| 22 | 3 (Михаил) | `ARMY__02.DAT` | `15` (Завод) | 1 | 3 | да | `settlement-actors` |
| 22 | 4 (Теймур) | `ARMY__00.DAT` | `0` (Лагерь) | 6 | 4 | да | `horde-camps` |
| 22 | 5 (Антон) | `ARMY__02.DAT` | `0` (Ополченец) | 9 | 5 | да | `settlement-actors` |
| 22 | 5 (Антон) | `ARMY__02.DAT` | `2` (Замок) | 1 | 5 | да | `settlement-actors` |
| 22 | 5 (Антон) | `ARMY__02.DAT` | `3` (Казарма) | 1 | 5 | да | `settlement-actors` |
| 22 | 5 (Антон) | `ARMY__02.DAT` | `4` (Лесопилка) | 1 | 5 | да | `settlement-actors` |
| 22 | 5 (Антон) | `ARMY__02.DAT` | `9` (Ферма) | 4 | 5 | да | `settlement-actors` |
| 22 | 6 (Кочет) | `ARMY__01.DAT` | `20` (Закованный воин) | 1 | 6 | **нет** | слот не грузится |
| 22 | 6 (Кочет) | `ARMY__03.DAT` | `12` (Яма-Ловушка) | 2 | 6 | да | `pits` |
| 22 | 6 (Кочет) | `ARMY__03.DAT` | `21` (Кочет) | 1 | 6 | да | `scenery-and-mages` |
| 22 | 7 | `ARMY__05.DAT` | `1` (Генерат. птиц) | 5 | 7 | да | `fauna-birds` |
