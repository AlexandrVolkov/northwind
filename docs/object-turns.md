# У каких объектов карт есть ход `AH = 1` (G93)

Отчёт сгенерирован командой `python3 tools/object_turns_audit.py --write`.
Проверены все **79** уникальных пар `(армия, шаблон)` из сценариев 12 карт:
- подключён ход в `Skirmish.WalkPool`: **70**
- без скрипта (`WRK = 0`): **7**
- **ХОДА НЕТ / не подключён:** **2**

## Список «хода нет» / не найден вызов

- **`ARMY__00.DAT:15`** (`WRK 29B`, карты `[4]`): `StepScenery` → `OriginalObjectScripts.Disease` (B07).
- **`ARMY__00.DAT:28`** (`WRK 488`, карты `[5]`): `StepScenery` → `OriginalObjectScripts.Orb` (B07).

## Отдельно: запросы `AH = 0, 2, 4, 8`

| `AH` | Кто зовёт в оригинале | Кто зовёт в порте |
| :---: | --- | --- |
| `0` | Создание объекта (`A758` / `2627` / `9727`) | `StartBuildingScripts` (`SkirmishBuildingScripts.cs`), `ArrivalInit` (`SkirmishCampaign.cs`), `OriginalEffectPool.Create` (`SkirmishEffects.cs`), `CampInit` (`SkirmishHorde.cs`) |
| `1` | Обход `42BB` (каждый объект в пуле) | `Skirmish.WalkPool` → `UpdateObject` → `StepScenery` / `StepBuilding` / `StepMage` / `UpdateUnit` |
| `2` | Запрос действия / взаимодействия (шахта, кузница, предметы) | `StepBuildingScript` (шахта/продюсер), `OriginalItemRules` (`1243A`) |
| `4` | Вход / событие здания (`CB21` / `CAEE`) | `SkirmishBuildingScripts.cs` / `OriginalBuildingScripts` |
| `8` | Осмотр / подбор объекта юнитом (`12406`, `902F`) | `SkirmishActionWorld.cs` (`case 0x12406`), `SkirmishContainers.cs`, `SkirmishGroundItems.cs` (`#1000`) |

## Полная таблица шаблонов 12 карт

| Файл | Шаблон | `WRK` | `AH` в прологе | Карты | Путь от `WalkPool` | Статус |
| --- | ---: | :---: | :---: | --- | --- | --- |
| `ARMY__00.DAT` | 0 | `0` | `—` | `[1, 2, 3, 4, 5, 6, 7, 8, 9, 22]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__00.DAT` | 15 | `29B` | `0,1,8` | `[4]` | `StepScenery` → `OriginalObjectScripts.Disease` (B07) | **ХОДА НЕТ** |
| `ARMY__00.DAT` | 24 | `3A9` | `0,1,8` | `[10]` | `StepScenery` → `RunRockfall` → `Exit` | **подключён** |
| `ARMY__00.DAT` | 28 | `488` | `0,1,8` | `[5]` | `StepScenery` → `OriginalObjectScripts.Orb` (B07) | **ХОДА НЕТ** |
| `ARMY__00.DAT` | 29 | `499` | `0,1,8` | `[1, 3, 5, 7, 8, 9, 21]` | `StepScenery` → `StepCaptive` → `Captive` | **подключён** |
| `ARMY__01.DAT` | 1 | `7F` | `0,1,2` | `[3]` | `UpdateUnit` (скрипт юнита / 8227) | **подключён** |
| `ARMY__01.DAT` | 2 | `FE` | `0,1,2` | `[3]` | `UpdateUnit` (скрипт юнита / 8227) | **подключён** |
| `ARMY__01.DAT` | 3 | `24D` | `0,1,2` | `[3]` | `StepBuilding` → `StepBuildingScript` (`OriginalBuildingScripts`) | **подключён** |
| `ARMY__01.DAT` | 4 | `354` | `0,1` | `[3]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__01.DAT` | 5 | `0` | `—` | `[3]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__01.DAT` | 6 | `3ED` | `0,1,2` | `[3]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__01.DAT` | 7 | `4F0` | `0,1,2` | `[3]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__01.DAT` | 8 | `569` | `0,1` | `[3]` | `StepBuilding` → `StepLineScript` → `Fence` | **подключён** |
| `ARMY__01.DAT` | 9 | `61E` | `0,1` | `[3]` | `StepBuilding` → `StepLineScript` → `Fence` | **подключён** |
| `ARMY__01.DAT` | 10 | `6D4` | `0,1` | `[3]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__01.DAT` | 12 | `7F` | `0,1,2` | `[3]` | `UpdateUnit` (скрипт юнита / 8227) | **подключён** |
| `ARMY__01.DAT` | 13 | `896` | `0,1` | `[3]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__01.DAT` | 15 | `A77` | `0,1,2` | `[3]` | `UpdateUnit` (рабочий орды A77) | **подключён** |
| `ARMY__01.DAT` | 18 | `CE3` | `0,1,2` | `[5]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__01.DAT` | 20 | `F64` | `0,1` | `[2, 22]` | `StepScenery` → `StepCaptive` | **подключён** |
| `ARMY__01.DAT` | 21 | `FD1` | `0,1` | `[6]` | `StepScenery` → `StepCaptive` | **подключён** |
| `ARMY__02.DAT` | 0 | `0` | `—` | `[1, 2, 4, 5, 7, 8, 9, 21, 22]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__02.DAT` | 1 | `7F` | `0,1,2` | `[1, 2, 3, 4, 5, 6, 8, 21]` | `UpdateUnit` (8227) | **подключён** |
| `ARMY__02.DAT` | 2 | `FE` | `0,1,2` | `[1, 2, 3, 4, 5, 6, 7, 8, 9, 21, 22]` | `StepBuilding` → `StepBuildingScript` (замок 0FE) | **подключён** |
| `ARMY__02.DAT` | 3 | `263` | `0,1,2` | `[2, 3, 4, 5, 6, 8, 22]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 4 | `354` | `0,1` | `[2, 3, 4, 5, 6, 8, 22]` | `StepBuilding` → `StepBuildingScript` (лесопилка 354) | **подключён** |
| `ARMY__02.DAT` | 5 | `454` | `0,1` | `[2, 3, 4, 5, 6, 8]` | `StepBuilding` → `StepLineScript` → `Fence` | **подключён** |
| `ARMY__02.DAT` | 6 | `524` | `0,1,2,4` | `[9]` | `StepBuilding` → `StepBuildingScript` (шахта 524) | **подключён** |
| `ARMY__02.DAT` | 7 | `6A1` | `0,1` | `[3]` | `StepBuilding` → `StepLineScript` → `Fence` | **подключён** |
| `ARMY__02.DAT` | 9 | `756` | `0,1` | `[1, 2, 3, 4, 5, 6, 7, 8, 9, 22]` | `UpdateUnit` (рабочий 756/7F5) | **подключён** |
| `ARMY__02.DAT` | 10 | `7F5` | `0,1,2` | `[1]` | `UpdateUnit` (носильщик 7F5) | **подключён** |
| `ARMY__02.DAT` | 12 | `ACE` | `0,1,2` | `[8]` | `StepBuilding` → `StepBuildingScript` (лаборатория ACE) | **подключён** |
| `ARMY__02.DAT` | 13 | `CB9` | `0,1` | `[2, 3, 4, 5, 6, 8]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 14 | `D85` | `0,1` | `[3, 5, 6, 8]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 15 | `E7B` | `0,1,2` | `[2, 3, 4, 5, 6, 8, 22]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 16 | `F86` | `0,1,2` | `[5, 6, 8]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 18 | `0` | `—` | `[3, 5, 6, 8]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__02.DAT` | 20 | `10F1` | `0,1,2` | `[1, 7, 9, 21]` | `UpdateUnit` (предводитель 10F1) | **подключён** |
| `ARMY__02.DAT` | 21 | `11B4` | `—` | `[3, 5]` | `UpdateUnit` (юнит 11B4) | **подключён** |
| `ARMY__02.DAT` | 22 | `122D` | `0,1,2` | `[3, 5, 6, 8]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 23 | `131E` | `0,1` | `[3, 5, 6, 8]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 24 | `137A` | `0,1` | `[3]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__02.DAT` | 26 | `1462` | `0,1,2` | `[5]` | `StepBuilding` → `StepBuildingScript` | **подключён** |
| `ARMY__03.DAT` | 2 | `189` | `0,1` | `[1, 4, 5, 6, 7, 9]` | `StepScenery` → `RunRockfall` → `Rockfall` | **подключён** |
| `ARMY__03.DAT` | 3 | `212` | `0,1` | `[1]` | `StepMage` (фантом Олега 212) | **подключён** |
| `ARMY__03.DAT` | 4 | `2B9` | `0,1` | `[4, 5]` | `StepScenery` → `RunRockfall` → `Face` | **подключён** |
| `ARMY__03.DAT` | 5 | `3F8` | `0,1` | `[3, 6, 9]` | `StepScenery` → `RunRockfall` → `Wall` | **подключён** |
| `ARMY__03.DAT` | 7 | `624` | `0,1` | `[5, 8, 10]` | `StepScenery` → `RunRockfall` → `Tree` | **подключён** |
| `ARMY__03.DAT` | 8 | `6BA` | `0,1,8` | `[4, 7, 8, 9]` | `UpdateUnit` → `BirdHandlers` (`IsRaven`) | **подключён** |
| `ARMY__03.DAT` | 9 | `71A` | `0,1,8` | `[1]` | `StepScenery` → `StepContainer` | **подключён** |
| `ARMY__03.DAT` | 10 | `7CE` | `0,1` | `[9]` | `StepScenery` → `StepContainer` | **подключён** |
| `ARMY__03.DAT` | 11 | `7DF` | `0,1` | `[7]` | `StepScenery` → `StepContainer` | **подключён** |
| `ARMY__03.DAT` | 12 | `7F0` | `0,1` | `[1, 2, 10, 22]` | `StepScenery` → `StepPit` | **подключён** |
| `ARMY__03.DAT` | 13 | `8EC` | `0,1,2` | `[1]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 14 | `DBF` | `0,1,2` | `[9]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 15 | `1297` | `0,1,2` | `[7]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 16 | `16C8` | `0,1,2` | `[4]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 17 | `1A6E` | `0,1,2` | `[5]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 18 | `1D72` | `0,1,2` | `[5]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 19 | `1F39` | `0,1,2` | `[6]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 20 | `2111` | `0,1,2` | `[8]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 21 | `2499` | `0,1,2` | `[2, 22]` | `StepMage` (маг/отшельник) | **подключён** |
| `ARMY__03.DAT` | 22 | `0` | `—` | `[3]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__03.DAT` | 23 | `0` | `—` | `[3]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__03.DAT` | 24 | `2710` | `0,1,8` | `[1]` | `StepScenery` → `StepManuscript` → `Manuscript(..., 1, ...)` | **подключён** |
| `ARMY__03.DAT` | 25 | `2780` | `0,1` | `[7]` | `StepScenery` → `StepManuscript` → `Manuscript(..., 1, ...)` | **подключён** |
| `ARMY__03.DAT` | 26 | `278D` | `0,1` | `[9]` | `StepScenery` → `StepManuscript` → `Manuscript(..., 1, ...)` | **подключён** |
| `ARMY__03.DAT` | 27 | `279A` | `0,1` | `[10, 21]` | `StepScenery` → `RunRockfall` → `Dragon` | **подключён** |
| `ARMY__03.DAT` | 28 | `29F1` | `0,1` | `[2, 3, 4, 6, 8, 10]` | `SkirmishBirds` (генератор птиц 29F1) | **подключён** |
| `ARMY__03.DAT` | 29 | `2A6B` | `0,1` | `[2, 3, 4, 6, 8, 21]` | `StepScenery` → `RunRockfall` → `Chest` | **подключён** |
| `ARMY__03.DAT` | 30 | `2B63` | `0,1` | `[1, 2, 4, 5, 6, 7, 8, 9]` | `StepScenery` → `StepContainer` | **подключён** |
| `ARMY__03.DAT` | 31 | `2B74` | `0,1` | `[2, 3, 4, 6, 8]` | `StepScenery` → `StepPit` (или ловушка) | **подключён** |
| `ARMY__03.DAT` | 33 | `2C6D` | `0,1` | `[1, 2, 4, 7, 8, 9]` | `StepScenery` → `StepContainer` (`JugPhantom`) | **подключён** |
| `ARMY__03.DAT` | 34 | `2D08` | `0,1` | `[5]` | `StepScenery` → `RunRockfall` → `Talking` | **подключён** |
| `ARMY__05.DAT` | 0 | `0` | `—` | `[1, 5]` | нет (`WRK = 0`) | **без скрипта** |
| `ARMY__05.DAT` | 1 | `70` | `0,1` | `[1, 2, 3, 4, 5, 6, 7, 8, 9, 22]` | `SkirmishBirds` (`AddGenerator`, генератор зверей 70) | **подключён** |
| `ARMY__05.DAT` | 2 | `EA` | `0,1` | `[1, 2, 3, 4, 5, 6, 7, 8, 9]` | `UpdateUnit` (`InitializeFauna`) | **подключён** |
| `ARMY__05.DAT` | 3 | `1A8` | `0,1` | `[1, 2, 3, 4, 5, 6, 7, 8, 9]` | `UpdateUnit` (`InitializeFauna`) | **подключён** |
| `ARMY__05.DAT` | 4 | `2A2` | `0,1` | `[1, 2, 4, 5, 6, 7, 8, 9]` | `UpdateUnit` (`InitializeFauna`) | **подключён** |

## Что сделать Claude

1. Проверить позиции из раздела «хода нет» (если непустой); при каждом новом объекте сценария запускать `python3 tools/object_turns_audit.py --check` и `tests/test_object_turns.py`.
2. Для `ARMY__00.DAT:15` (Болезнь) и `ARMY__00.DAT:28` (Шар прозрения) держать в силе проверки `B07` — убедиться, что `StepScenery` вызывает их `AH = 1` в сцене, а не только в unit-тесте.
