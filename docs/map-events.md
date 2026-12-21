# C118. События и специальные объекты карт

[Аудитор](../tools/map_events_audit.py), [снимок](../tests/fixtures/map-events.json), [проверки](../tests/test_map_events_audit.py). G1/G11 импортируются только для чтения; их документы и инструменты не правились.

Это инвентаризация сценарных записей всех карт 1–10, 21, 22 и статический поиск загрузчиков/вызовов. Она отделяет начальную загрузку от наличия перенесённой функции: ported у WRK не означает, что объект попал в сцену и его тик вызывается. Успехов диалога/прохождения из регулярного выражения не выводим. Полные тексты разговоров — отдельная задача Gemini G64.

Координаты таблиц — клетки (raw X/Y >> 5). Все отдельные записи, владельцы, +14/+19 и необъяснённые байты +22..+26 сохранены в снимке с хешами. Это входы триггеров, а не выдуманные условия: смысл полей определяется конкретным WRK. Обычные войска/производственные здания других армий не дублируются как события.

## Исправление ложного пропуска G1

Отдельный загрузчик выходов ARMY__00:24 обнаружен в текущем SkirmishRockfall: **True**. Оба выхода карты 10 помещаются в _rockfalls, получают ExitKind и тикаются через OriginalObjectScripts.Exit. Их невидимость (DAT 80000h) и отсутствие актёра в SceneryTemplates не означают отсутствия триггера. Нативный 3A9 каждые 64 такта проверяет прямоугольник и вызывает FS:1A3 с AL=3; прежний [оракул выхода](../tests/fixtures/obj-exit.json) уже существует. Его не переносили повторно.

## Три приоритетных неподключённых случая

| Случай | Карты / WRK | Проблема загрузки/тика | Нативный результат |
|---|---|---|---|
| Прикованный воин ARMY__01:20 | 2,22 / F64 | В слоте 6 не грузится как actor; Shackled не вызывается | После смерти и отсчёта до FAh освобождает ARMY__01:19 владельца 4, +31=8 |
| Тюрьма ARMY__01:21 | 6 / FD1 | Нет загрузки слота 6; kind 28 исключён из расписания зданий | После разрушения создаёт тот же шаблон 19, +31=14h |
| Шар прозрения ARMY__00:28 | 5 / 488→218 | Нет начальной загрузки в _groundItems; динамический SpawnGroundItem уже есть | AH=8 отдаёт предмет 10h и обнуляет груз/здоровье; объект гаснет до FAh и удаляется |

[Три нативных сценария](../tools/verify_map_events.py), [48 случаев / 1536 снимков](../tests/fixtures/map-events-oracle.json), [C#](../tests/MapEventOracleChecks.cs), [шесть поломок](../tests/test_map_events_oracle.py). Использованы настоящие OBE-записи из MAP_2_07, MAP_22_07, MAP_6_07, MAP_5_07, проверенные по смещению в оригинальном файле. Разрушение/подбор в такты 0/7/15 — явный вход стенда, фазы счётчика 0/125, отказ/успех аллокатора и временно занятая клетка предмета. После удаления объект больше не тикается. Сверены запись, новый +31, AX выдачи и порядок служб.

Граница: A758, удаление FS:15, D2D1/FS:157 и upkeep FS:8D — записанные службы. Проверяются аргументы/ответы и логика самих WRK; реальный бой, аллокатор/инициализация освобождённого воина, его дальнейшие действия и применение предмета 10h не входят. Ни один из этих мостов не получил новый статус ported. Примечание оригинала: тюрьма при первом флаге перерисовки сбрасывает +14 и ставит здоровье 14h, поэтому внешнее обнуление здоровья в такт 0 не разрушает её; четыре таких случая в фикстуре остаются живыми.

## Сводка карт

| Карта | Всего объектов | Специальных | Типов | Статически найдена загрузка |
|---:|---:|---:|---:|---:|
| 1 | 80 | 15 | 10 | 14 |
| 2 | 246 | 24 | 9 | 23 |
| 3 | 449 | 31 | 8 | 31 |
| 4 | 131 | 29 | 11 | 28 |
| 5 | 282 | 27 | 10 | 26 |
| 6 | 243 | 36 | 9 | 35 |
| 7 | 76 | 11 | 9 | 11 |
| 8 | 314 | 35 | 10 | 35 |
| 9 | 82 | 18 | 10 | 18 |
| 10 | 36 | 36 | 5 | 36 |
| 21 | 12 | 3 | 3 | 3 |
| 22 | 51 | 10 | 4 | 9 |

## Карта 1

Сценарий: `assets/imported/scenario.json`; участников 8, выбранный портом соперник 1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 4/4 | [4]; 116,45; 79,115; 49,114; 18,114 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 126,105 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Камнепад / ловушка/дракон | ARMY__03.DAT:2 | 189 / ported | 1/1 | [6]; 121,111 | подключён: SkirmishRockfall → Rockfall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Фантом / фантом | ARMY__03.DAT:3 | 212 / ported | 1/0 | [0]; 13,29 | подключён: SkirmishRufin → OriginalPhantom (но слот 0 карты 1 не грузится по G1) [OriginalPhantom.cs](../scripts/OriginalPhantom.cs), [SkirmishRufin.cs](../scripts/SkirmishRufin.cs) |
| Сундук+сирен. / контейнер/порождение | ARMY__03.DAT:9 | 71A / ported | 1/1 | [6]; 119,6 | подключён: SkirmishContainers → OriginalContainer.Step [OriginalContainer.cs](../scripts/OriginalContainer.cs), [SkirmishContainers.cs](../scripts/SkirmishContainers.cs) |
| Яма-Ловушка / ловушка/дракон | ARMY__03.DAT:12 | 7F0 / ported | 2/2 | [6]; 126,39; 126,43 | подключён: SkirmishPits → OriginalPit.Step [OriginalPit.cs](../scripts/OriginalPit.cs) |
| Руфин / диалог/квест отшельника | ARMY__03.DAT:13 | 8EC / ported | 1/1 | [6]; 108,107 | подключён: SkirmishRufin → OriginalRufin.Step [OriginalRufin.cs](../scripts/OriginalRufin.cs), [SkirmishRufin.cs](../scripts/SkirmishRufin.cs) |
| Рукопись 1 / контейнер/порождение | ARMY__03.DAT:24 | 2710 / ported | 1/1 | [6]; 121,112 | подключён: SkirmishActionWorld → Manuscript [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 2/2 | [6]; 93,4; 123,13 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Кувшин+фантом / контейнер/порождение | ARMY__03.DAT:33 | 2C6D / ported | 1/1 | [6]; 10,32 | подключён: SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.

Не найдена начальная загрузка:

- `ARMY__03.DAT:3` слот 0, запись 3, клетка [13, 29]: ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон)

## Карта 2

Сценарий: `assets/imported/maps/02/scenario.json`; участников 8, выбранный портом соперник 5.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 5/5 | [4]; 14,42; 9,75; 45,119; 110,116; 118,17 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Закованный воин / пленник/тюрьма/порождение | ARMY__01.DAT:20 | F64 / ported | 1/0 | [6]; 95,52 | не подключён: Закованный воин (F64): Shackled не вызывается (и не загружается в G1) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Яма-Ловушка / ловушка/дракон | ARMY__03.DAT:12 | 7F0 / ported | 2/2 | [6]; 1,36; 2,40 | подключён: SkirmishPits → OriginalPit.Step [OriginalPit.cs](../scripts/OriginalPit.cs) |
| Кочет / диалог/квест отшельника | ARMY__03.DAT:21 | 2499 / ported | 1/1 | [6]; 78,119 | подключён: SkirmishRufin → OriginalKochet.Step [OriginalKochet.cs](../scripts/OriginalKochet.cs) |
| Генератор / сценарный маг/существо | ARMY__03.DAT:28 | 29F1 / ported | 2/2 | [6]; 81,118; 74,118 | подключён: SkirmishBirds → Generator [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Сундук+птицы / ловушка/дракон | ARMY__03.DAT:29 | 2A6B / ported | 1/1 | [6]; 2,115 | подключён: SkirmishRockfall → Chest [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 2/2 | [6]; 108,51; 13,2 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Яма много. / сценарный маг/существо | ARMY__03.DAT:31 | 2B74 / ported | 9/9 | [6]; 91,114; 95,116; 95,109; 103,105; 67,98; 72,91; 71,95; 67,116; 74,112 | подключён: SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Кувшин+фантом / контейнер/порождение | ARMY__03.DAT:33 | 2C6D / ported | 1/1 | [6]; 117,56 | подключён: SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.

Не найдена начальная загрузка:

- `ARMY__01.DAT:20` слот 6, запись 3, клетка [95, 52]: шаблон поддерживается только в settlement-actors (HordeSlot); в слоте 6 не грузится

## Карта 3

Сценарий: `assets/imported/maps/03/scenario.json`; участников 8, выбранный портом соперник -1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 3/3 | [4]; 65,119; 83,119; 11,16 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 6,6 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Каменная стена / ловушка/дракон | ARMY__03.DAT:5 | 3F8 / ported | 4/4 | [6]; 127,39; 126,41; 125,43; 125,45 | подключён: SkirmishRockfall → Wall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Фарих / сценарный маг/существо | ARMY__03.DAT:22 | 0 / ported | 1/1 | [4]; 122,34 | подключён: SkirmishRufin / SkirmishScenery → OriginalMage0.Step [OriginalOnis.cs](../scripts/OriginalOnis.cs), [OriginalRufin.cs](../scripts/OriginalRufin.cs), [SkirmishRufin.cs](../scripts/SkirmishRufin.cs), [SkirmishScenery.cs](../scripts/SkirmishScenery.cs) |
| Закир / сценарный маг/существо | ARMY__03.DAT:23 | 0 / ported | 1/1 | [4]; 98,19 | подключён: SkirmishRufin / SkirmishScenery → OriginalMage0.Step [OriginalOnis.cs](../scripts/OriginalOnis.cs), [OriginalRufin.cs](../scripts/OriginalRufin.cs), [SkirmishRufin.cs](../scripts/SkirmishRufin.cs), [SkirmishScenery.cs](../scripts/SkirmishScenery.cs) |
| Генератор / сценарный маг/существо | ARMY__03.DAT:28 | 29F1 / ported | 4/4 | [4]; 123,31; 110,16; 92,14; 77,13 | подключён: SkirmishBirds → Generator [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Сундук+птицы / ловушка/дракон | ARMY__03.DAT:29 | 2A6B / ported | 2/2 | [6]; 9,92; 125,81 | подключён: SkirmishRockfall → Chest [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Яма много. / сценарный маг/существо | ARMY__03.DAT:31 | 2B74 / ported | 15/15 | [4]; 47,35; 31,17; 33,13; 64,38; 68,37; 74,38; 92,50; 113,42; 114,38; 105,38; 79,36; 76,36; 115,57; 118,58; 107,59 | подключён: SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.


## Карта 4

Сценарий: `assets/imported/maps/04/scenario.json`; участников 8, выбранный портом соперник -1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 4/4 | [4]; 49,8; 19,9; 82,116; 44,117 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Болезнь / предмет/сценарный объект | ARMY__00.DAT:15 | 29B / ported | 1/0 | [6]; 125,118 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Камнепад / ловушка/дракон | ARMY__03.DAT:2 | 189 / ported | 6/6 | [6]; 105,94; 103,99; 97,100; 91,103; 88,102; 102,93 | подключён: SkirmishRockfall → Rockfall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Каменное лицо / ловушка/дракон | ARMY__03.DAT:4 | 2B9 / ported | 2/2 | [6]; 122,41; 118,46 | подключён: SkirmishRockfall → Face [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Ворон / сценарный маг/существо | ARMY__03.DAT:8 | 6BA / ported | 3/3 | [6]; 123,113; 111,114; 115,104 | частично: SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Мирон / диалог/квест отшельника | ARMY__03.DAT:16 | 16C8 / ported | 1/1 | [6]; 118,121 | подключён: SkirmishRufin → OriginalMiron.Step [OriginalMiron.cs](../scripts/OriginalMiron.cs) |
| Генератор / сценарный маг/существо | ARMY__03.DAT:28 | 29F1 / ported | 2/2 | [6]; 116,117; 117,108 | подключён: SkirmishBirds → Generator [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Сундук+птицы / ловушка/дракон | ARMY__03.DAT:29 | 2A6B / ported | 2/2 | [6]; 118,6; 74,91 | подключён: SkirmishRockfall → Chest [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 1/1 | [6]; 78,74 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Яма много. / сценарный маг/существо | ARMY__03.DAT:31 | 2B74 / ported | 6/6 | [6]; 90,116; 96,111; 102,109; 107,104; 109,97; 103,104 | подключён: SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Кувшин+фантом / контейнер/порождение | ARMY__03.DAT:33 | 2C6D / ported | 1/1 | [6]; 75,83 | подключён: SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.

Не найдена начальная загрузка:

- `ARMY__00.DAT:15` слот 6, запись 32, клетка [125, 118]: ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) GroundItem/TickGroundItems обслуживают SpawnGroundItem; начального загрузчика этих записей не найдено.

## Карта 5

Сценарий: `assets/imported/maps/05/scenario.json`; участников 9, выбранный портом соперник 5.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 7/7 | [4]; 70,115; 37,112; 123,79; 118,22; 48,6; 108,5; 10,44 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Шар прозрения / предмет/сценарный объект | ARMY__00.DAT:28 | 488 / ported | 1/0 | [6]; 69,88 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 7,125 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Камнепад / ловушка/дракон | ARMY__03.DAT:2 | 189 / ported | 3/3 | [6]; 22,22; 17,23; 34,22 | подключён: SkirmishRockfall → Rockfall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Каменное лицо / ловушка/дракон | ARMY__03.DAT:4 | 2B9 / ported | 2/2 | [6]; 3,39; 0,38 | подключён: SkirmishRockfall → Face [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Живая елка / ловушка/дракон | ARMY__03.DAT:7 | 624 / ported | 8/8 | [6]; 37,125; 34,126; 31,125; 28,126; 52,126; 54,126; 57,125; 60,125 | подключён: SkirmishRockfall → Tree [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Магус / диалог/квест отшельника | ARMY__03.DAT:17 | 1A6E / ported | 1/1 | [6]; 27,23 | подключён: SkirmishRufin → OriginalMagus.Step [OriginalMagus.cs](../scripts/OriginalMagus.cs) |
| Кевин / диалог/квест отшельника | ARMY__03.DAT:18 | 1D72 / ported | 1/1 | [7]; 76,11 | подключён: SkirmishRufin → OriginalKevin.Step [OriginalKevin.cs](../scripts/OriginalKevin.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 2/2 | [6, 7]; 50,49; 79,3 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Говорящее / ловушка/дракон | ARMY__03.DAT:34 | 2D08 / ported | 1/1 | [6]; 7,1 | подключён: SkirmishRockfall → Talking [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.

Не найдена начальная загрузка:

- `ARMY__00.DAT:28` слот 6, запись 36, клетка [69, 88]: ни один загрузчик Skirmish не обрабатывает эту пару (файл армии, шаблон) GroundItem/TickGroundItems обслуживают SpawnGroundItem; начального загрузчика этих записей не найдено.

## Карта 6

Сценарий: `assets/imported/maps/06/scenario.json`; участников 8, выбранный портом соперник -1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 4/4 | [4]; 80,9; 6,26; 9,76; 37,113 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Тюрьма / пленник/тюрьма/порождение | ARMY__01.DAT:21 | FD1 / ported | 1/0 | [6]; 64,29 | не подключён: Тюрьма (FD1, k=28): k>=20 не шагается в SkirmishBuildingScripts (и не загружается в G1) [OriginalBuildingScripts.cs](../scripts/OriginalBuildingScripts.cs) |
| Камнепад / ловушка/дракон | ARMY__03.DAT:2 | 189 / ported | 2/2 | [6]; 46,32; 57,30 | подключён: SkirmishRockfall → Rockfall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Каменная стена / ловушка/дракон | ARMY__03.DAT:5 | 3F8 / ported | 6/6 | [6]; 53,127; 41,125; 39,126; 43,126; 55,126; 57,127 | подключён: SkirmishRockfall → Wall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Гарик / диалог/квест отшельника | ARMY__03.DAT:19 | 1F39 / ported | 1/1 | [6]; 52,41 | подключён: SkirmishRufin → OriginalGarik.Step [OriginalGarik.cs](../scripts/OriginalGarik.cs) |
| Генератор / сценарный маг/существо | ARMY__03.DAT:28 | 29F1 / ported | 2/2 | [6]; 48,42; 58,40 | подключён: SkirmishBirds → Generator [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Сундук+птицы / ловушка/дракон | ARMY__03.DAT:29 | 2A6B / ported | 2/2 | [6]; 114,3; 9,113 | подключён: SkirmishRockfall → Chest [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 1/1 | [6]; 3,41 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Яма много. / сценарный маг/существо | ARMY__03.DAT:31 | 2B74 / ported | 17/17 | [6]; 51,28; 43,28; 33,31; 25,36; 23,48; 37,51; 42,56; 52,55; 63,52; 72,46; 78,33; 80,19; 72,17; 67,19; 63,22; 58,23; 57,29 | подключён: SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.

Не найдена начальная загрузка:

- `ARMY__01.DAT:21` слот 6, запись 5, клетка [64, 29]: шаблон поддерживается только в settlement-actors (HordeSlot); в слоте 6 не грузится

## Карта 7

Сценарий: `assets/imported/maps/07/scenario.json`; участников 8, выбранный портом соперник 1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 3/3 | [4]; 23,4; 47,7; 117,57 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 123,123 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Камнепад / ловушка/дракон | ARMY__03.DAT:2 | 189 / ported | 1/1 | [6]; 110,104 | подключён: SkirmishRockfall → Rockfall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Ворон / сценарный маг/существо | ARMY__03.DAT:8 | 6BA / ported | 1/1 | [6]; 12,88 | частично: SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Сундук+шар / контейнер/порождение | ARMY__03.DAT:11 | 7DF / ported | 1/1 | [6]; 47,55 | подключён: SkirmishContainers → OriginalContainer.Step [OriginalContainer.cs](../scripts/OriginalContainer.cs), [SkirmishContainers.cs](../scripts/SkirmishContainers.cs) |
| Ирвил / диалог/квест отшельника | ARMY__03.DAT:15 | 1297 / ported | 1/1 | [6]; 108,95 | подключён: SkirmishRufin → OriginalIrvil.Step [OriginalIrvil.cs](../scripts/OriginalIrvil.cs) |
| Рукопись 2 / контейнер/порождение | ARMY__03.DAT:25 | 2780 / ported | 1/1 | [6]; 110,105 | подключён: SkirmishActionWorld → Manuscript [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 1/1 | [6]; 122,1 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Кувшин+фантом / контейнер/порождение | ARMY__03.DAT:33 | 2C6D / ported | 1/1 | [6]; 124,9 | подключён: SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.


## Карта 8

Сценарий: `assets/imported/maps/08/scenario.json`; участников 8, выбранный портом соперник 5.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 5/5 | [4]; 9,62; 13,84; 34,14; 66,13; 120,40 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 123,10 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Живая елка / ловушка/дракон | ARMY__03.DAT:7 | 624 / ported | 8/8 | [6]; 54,2; 56,4; 57,2; 59,3; 29,2; 32,3; 34,2; 36,2 | подключён: SkirmishRockfall → Tree [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Ворон / сценарный маг/существо | ARMY__03.DAT:8 | 6BA / ported | 6/6 | [6]; 100,14; 104,20; 108,15; 104,15; 108,20; 100,20 | частично: SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Эфил / диалог/квест отшельника | ARMY__03.DAT:20 | 2111 / ported | 1/1 | [6]; 106,11 | подключён: SkirmishRufin → OriginalEfil.Step [OriginalEfil.cs](../scripts/OriginalEfil.cs) |
| Генератор / сценарный маг/существо | ARMY__03.DAT:28 | 29F1 / ported | 2/2 | [6]; 101,10; 110,11 | подключён: SkirmishBirds → Generator [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Сундук+птицы / ловушка/дракон | ARMY__03.DAT:29 | 2A6B / ported | 2/2 | [6]; 2,119; 1,5 | подключён: SkirmishRockfall → Chest [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 1/1 | [6]; 11,1 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Яма много. / сценарный маг/существо | ARMY__03.DAT:31 | 2B74 / ported | 8/8 | [6]; 105,13; 107,13; 104,16; 106,5; 92,23; 95,27; 98,32; 104,33 | подключён: SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Кувшин+фантом / контейнер/порождение | ARMY__03.DAT:33 | 2C6D / ported | 1/1 | [6]; 24,1 | подключён: SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.


## Карта 9

Сценарий: `assets/imported/maps/09/scenario.json`; участников 8, выбранный портом соперник 2.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 3/3 | [4]; 41,15; 70,16; 17,35 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 125,107 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Камнепад / ловушка/дракон | ARMY__03.DAT:2 | 189 / ported | 1/1 | [6]; 78,103 | подключён: SkirmishRockfall → Rockfall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Каменная стена / ловушка/дракон | ARMY__03.DAT:5 | 3F8 / ported | 6/6 | [6]; 42,4; 43,2; 45,1; 58,1; 56,2; 54,1 | подключён: SkirmishRockfall → Wall [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Ворон / сценарный маг/существо | ARMY__03.DAT:8 | 6BA / ported | 1/1 | [2]; 99,35 | частично: SkirmishBirds / BirdHandlers ведёт ворона (12B29/12AE1/12BA3); WRK-обёртка OriginalObjectScripts.Raven не вызывается [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |
| Cундук+розов. / контейнер/порождение | ARMY__03.DAT:10 | 7CE / ported | 1/1 | [6]; 10,14 | подключён: SkirmishContainers → OriginalContainer.Step [OriginalContainer.cs](../scripts/OriginalContainer.cs), [SkirmishContainers.cs](../scripts/SkirmishContainers.cs) |
| Онис / диалог/квест отшельника | ARMY__03.DAT:14 | DBF / ported | 1/1 | [6]; 101,113 | подключён: SkirmishRufin → OriginalOnis.Step [OriginalOnis.cs](../scripts/OriginalOnis.cs) |
| Рукопись 3 / контейнер/порождение | ARMY__03.DAT:26 | 278D / ported | 1/1 | [6]; 78,105 | подключён: SkirmishActionWorld → Manuscript [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Кувшин+золото / контейнер/порождение | ARMY__03.DAT:30 | 2B63 / ported | 2/2 | [6]; 85,65; 9,110 | подключён: SkirmishContainers / SkirmishPits → OriginalArmy03Effects [OriginalArmy03Effects.cs](../scripts/OriginalArmy03Effects.cs), [SkirmishPits.cs](../scripts/SkirmishPits.cs) |
| Кувшин+фантом / контейнер/порождение | ARMY__03.DAT:33 | 2C6D / ported | 1/1 | [6]; 1,107 | подключён: SkirmishContainers (21.12: OriginalObjectScripts.JugPhantom; спавнит ARMY__03:32 через Phantom32Handlers) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.


## Карта 10

Сценарий: `assets/imported/maps/10/scenario.json`; участников 8, выбранный портом соперник -1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Выход / выход с уровня | ARMY__00.DAT:24 | 3A9 / ported | 2/2 | [6]; 32,38; 18,18 | подключён: SkirmishRockfall → Exit (#927) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs), [SkirmishMain.cs](../scripts/SkirmishMain.cs) |
| Живая елка / ловушка/дракон | ARMY__03.DAT:7 | 624 / ported | 11/11 | [6]; 14,28; 18,27; 15,26; 11,27; 23,29; 21,31; 22,33; 20,34; 18,29; 14,42; 14,45 | подключён: SkirmishRockfall → Tree [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Яма-Ловушка / ловушка/дракон | ARMY__03.DAT:12 | 7F0 / ported | 21/21 | [6]; 17,37; 17,39; 15,40; 19,40; 19,38; 5,29; 7,29; 9,29; 3,30; 6,31; 8,25; 14,22; 8,22; 23,37; 11,24; 4,32; 21,45; 22,47; 20,43; 22,43; 9,31 | подключён: SkirmishPits → OriginalPit.Step [OriginalPit.cs](../scripts/OriginalPit.cs) |
| Дракон / ловушка/дракон | ARMY__03.DAT:27 | 279A / ported | 1/1 | [6]; 14,31 | подключён: SkirmishRockfall → Dragon [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Генератор / сценарный маг/существо | ARMY__03.DAT:28 | 29F1 / ported | 1/1 | [6]; 15,31 | подключён: SkirmishBirds → Generator [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishBirds.cs](../scripts/SkirmishBirds.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.


## Карта 21

Сценарий: `assets/imported/maps/21/scenario.json`; участников 8, выбранный портом соперник -1.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Кувш. фантома / предмет/сценарный объект | ARMY__00.DAT:29 | 499 / ported | 1/1 | [6]; 71,27 | подключён: SkirmishGroundItems → OriginalObjectScripts.GroundItem / TakeGroundItem [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Дракон / ловушка/дракон | ARMY__03.DAT:27 | 279A / ported | 1/1 | [6]; 103,35 | подключён: SkirmishRockfall → Dragon [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |
| Сундук+птицы / ловушка/дракон | ARMY__03.DAT:29 | 2A6B / ported | 1/1 | [6]; 74,65 | подключён: SkirmishRockfall → Chest [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs), [SkirmishRockfall.cs](../scripts/SkirmishRockfall.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.


## Карта 22

Сценарий: `assets/imported/maps/22/scenario.json`; участников 8, выбранный портом соперник 5.

| Объект / категория | Армия:шаблон | WRK / статус | Штук / загружено | Слоты / клетки | Вызов в порте |
|---|---|---|---:|---|---|
| Лагерь / лагерь/маяк | ARMY__00.DAT:0 | 0 / ported | 6/6 | [4]; 14,42; 12,20; 9,75; 45,119; 110,116; 118,17 | частично: CampInit (AH=0) вызван, но шаг Camp (AH=1) не подключён [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Закованный воин / пленник/тюрьма/порождение | ARMY__01.DAT:20 | F64 / ported | 1/0 | [6]; 95,52 | не подключён: Закованный воин (F64): Shackled не вызывается (и не загружается в G1) [OriginalObjectScripts.cs](../scripts/OriginalObjectScripts.cs) |
| Яма-Ловушка / ловушка/дракон | ARMY__03.DAT:12 | 7F0 / ported | 2/2 | [6]; 1,36; 2,40 | подключён: SkirmishPits → OriginalPit.Step [OriginalPit.cs](../scripts/OriginalPit.cs) |
| Кочет / диалог/квест отшельника | ARMY__03.DAT:21 | 2499 / ported | 1/1 | [6]; 78,119 | подключён: SkirmishRufin → OriginalKochet.Step [OriginalKochet.cs](../scripts/OriginalKochet.cs) |

Деревья развития из списка армий SCN (общие файлы, не уникальное дерево каждой карты): ARMY__00.TRE: 31 узлов, 5 исходных ненулевых unmet; ARMY__01.TRE: 24 узлов, 3 исходных ненулевых unmet; ARMY__02.TRE: 36 узлов, 8 исходных ненулевых unmet; ARMY__03.TRE: 1 узлов, 0 исходных ненулевых unmet; ARMY__05.TRE: 1 узлов, 0 исходных ненулевых unmet.

Не найдена начальная загрузка:

- `ARMY__01.DAT:20` слот 6, запись 3, клетка [95, 52]: шаблон поддерживается только в settlement-actors (HordeSlot); в слоте 6 не грузится

## Что сделать Claude

1. В SkirmishScenery.InitializeScenery/SceneryTemplates включить ARMY__01:20/21 из нейтрального слота 6; прикованного воина вести OriginalObjectScripts.Shackled, тюрьму — OriginalBuildingScripts.Run kind 28. Создание 19-го шаблона после разрушения должно идти через существующий A758/пул с владельцем 4 и точным +31.
2. В загрузчике исходных предметов использовать уже существующий GroundItem/_groundItems для ARMY__00:15/28 (болезнь карты 4 и шар карты 5). SpawnGroundItem обрабатывает только динамическое появление и не заменяет чтение OBE. Не повторять AH=0 без проверки: сценарные записи уже инициализированы оригиналом.
3. Проверить отсутствующий начальный фантом ARMY__03:3 карты 1 отдельно от динамического создания через заклинание. Код FAE3A/OriginalPhantom уже сверен; наличие этого кода само по себе не загружает исходную запись.
4. Деревья: InitializeAi по-прежнему выдаёт большинству слотов TRE армии 2, орде — армии 1. Список файлов SCN и узлы в этом отчёте — данные оригинала, а не доказательство корректного дерева каждого участника. Подключать по реальной армии/роли и порядку загрузчика; проверить условия OriginalTechRules.Complete и исследования.

После подключения повторить map-event-oracle, campaign-walk и проверки соответствующих диалогов/предметов. Это перечисление сценарных входов и статических связей; прохождение всех событий, сроки/частоты полного кадра и неизвестные поля не объявляются проверенными. Файлы Claude и Gemini не правились.

Обновление: `python tools/map_events_audit.py --write`; актуальность: `--check`.
