# Покрытие сюжетных объектов и предметов в порте (G81)

Отчёт сгенерирован автоматически командой `python3 tools/campaign_objects_coverage.py --write`.
Сверяет все сюжетные/особые шаблоны (`ARMY__00`, `ARMY__03`, `ARMY__01:20,21`) на 12 картах
с методами `scripts/*.cs` и проверками `tests/*.cs`.

## Итог

- Всего сюжетных/особых шаблонов на 12 картах: **38**.
- Без обработчика в порте: **0**.
- С обработчиком, но **без сценарного теста схватки** (только unit/Unicorn-проверка `Original*Checks`): **11**.

## Полная таблица объектов

| Шаблон | Имя | Карты | Шт. | Метод порта | Проверка (режим и имя) | Что видит игрок |
| --- | --- | --- | ---: | --- | --- | --- |
| `ARMY__00.DAT:0` | Лагерь | `[1, 2, 3, 4, 5, 6, 7, 8, 9, 22]` | 44 | scripts/SkirmishHorde.cs (`InitializeHorde`) | skirmish-ai: `SkirmishHordeChecks` | Лагерь орды; ставит шатры и выпускает налёты. |
| `ARMY__00.DAT:15` | Болезнь | `[4]` | 1 | scripts/SkirmishCaptives.cs (`InitializeStoryObjects`) | story-objects: `StoryObjectChecks` | Предмет «Болезнь» на земле (`+31=0x13`); подбирается. |
| `ARMY__00.DAT:24` | Выход | `[10]` | 2 | scripts/SkirmishRockfall.cs (`InitializeRockfalls`, `LevelExit`) | skirmish-ai: `FaunaChecks` (`LevelExitChecks`) | Невидимый выход карты 10; подход юнита s0..s2 запускает победу `[1EC6]=3`. |
| `ARMY__00.DAT:28` | Шар прозрения | `[5]` | 1 | scripts/SkirmishCaptives.cs (`InitializeStoryObjects`) | story-objects: `StoryObjectChecks` | Предмет «Шар прозрения» на земле (`+31=0x10`); подбирается. |
| `ARMY__00.DAT:29` | Кувш. фантома | `[1, 3, 5, 7, 8, 9, 21]` | 7 | scripts/SkirmishCaptives.cs (`InitializeStoryObjects`) + `SkirmishScenery.cs` | story-objects: `StoryObjectChecks` | Кувшин фантома на земле; исчезает после подбора. |
| `ARMY__01.DAT:20` | Закованный воин | `[2, 22]` | 2 | scripts/SkirmishCaptives.cs (`InitializeStoryObjects`, `TickCaptives`) | story-objects: `StoryObjectChecks`; skirmish-ai: `ChainedWarriorChecks` | Закованный воин; сломанный освобождает Заговоренного (`+31=8`). |
| `ARMY__01.DAT:21` | Тюрьма | `[6]` | 1 | scripts/SkirmishCaptives.cs (`InitializeStoryObjects`, `TickCaptives`) | story-objects: `StoryObjectChecks`; skirmish-ai: `BewitchedChecks` | Тюрьма; разрушенная освобождает Заговоренного (`+31=14h`). |
| `ARMY__03.DAT:2` | Камнепад | `[1, 4, 5, 6, 7, 9]` | 14 | scripts/SkirmishRockfall.cs (`InitializeRockfalls`, `RunRockfall`) | skirmish-ai: `RockfallChecks` | Ловушка-камнепад: бросает валуны (`тип 18h`) по юнитам в зоне 4×4. |
| `ARMY__03.DAT:3` | Фантом | `[1]` | 1 | scripts/SkirmishRufin.cs (`InitializePhantoms`, `SpawnPhantom`) | campaign-start-scene; skirmish-ai: `PhantomPlaceChecks`; original: `OriginalPhantomChecks` | Фантом (дух Олега на к.1); воюет и исчезает через `7Fh×8` обновлений. |
| `ARMY__03.DAT:4` | Каменное лицо | `[4, 5]` | 4 | scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Face`) | skirmish-ai: `FaunaChecks` (`StoneFaceChecks`) | Каменное лицо со сменой кадров скриптом `WRK 2B9`. |
| `ARMY__03.DAT:5` | Каменная стена | `[3, 6, 9]` | 16 | scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Wall`) | skirmish-ai: `FaunaChecks` (`StoneWallChecks`) | Каменная стена (`WRK 3F8`) на `plane=0`. |
| `ARMY__03.DAT:7` | Живая елка | `[5, 8, 10]` | 27 | scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Tree`) | skirmish-ai: `SceneryChecks` | Живая елка (`WRK 624`). |
| `ARMY__03.DAT:8` | Ворон | `[4, 7, 8, 9]` | 11 | scripts/SkirmishBirds.cs (`InitializeBirds`) | skirmish-ai: `BirdChecks` | Летающий ворон (`plane=2`). |
| `ARMY__03.DAT:9` | Сундук+сирен. | `[1]` | 1 | scripts/SkirmishContainers.cs + `SkirmishScenery.cs` | skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks` | Сундук с сиреневым камнем. |
| `ARMY__03.DAT:10` | Cундук+розов. | `[9]` | 1 | scripts/SkirmishContainers.cs + `SkirmishScenery.cs` | skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks` | Сундук с розовым камнем. |
| `ARMY__03.DAT:11` | Сундук+шар | `[7]` | 1 | scripts/SkirmishContainers.cs + `SkirmishScenery.cs` | skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks` | Сундук с хрустальным шаром. |
| `ARMY__03.DAT:12` | Яма-Ловушка | `[1, 2, 10, 22]` | 27 | scripts/SkirmishPits.cs (`InitializePits`, `TickPits`) | skirmish-ai: `PitChecks` | Яма-ловушка (`plane=0`). |
| `ARMY__03.DAT:13` | Руфин | `[1]` | 1 | scripts/SkirmishRufin.cs (`OriginalRufin.Step`) | original: `OriginalRufinChecks` (300 сл.); skirmish: `DialogChecks` | Маг Руфин (к.1): диалог, призыв фантома, посох. |
| `ARMY__03.DAT:14` | Онис | `[9]` | 1 | scripts/SkirmishRufin.cs (`OriginalOnis.Step`) | original: `OriginalOnisChecks` (100 сл.) | Маг Онис (к.9). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:15` | Ирвил | `[7]` | 1 | scripts/SkirmishRufin.cs (`OriginalIrvil.Step`) | original: `OriginalIrvilChecks` (100 сл.) | Маг Ирвил (к.7). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:16` | Мирон | `[4]` | 1 | scripts/SkirmishRufin.cs (`OriginalMiron.Step`) | original: `OriginalMironChecks` (50 сл.) | Маг Мирон (к.4). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:17` | Магус | `[5]` | 1 | scripts/SkirmishRufin.cs (`OriginalMagus.Step`) | original: `OriginalMagusChecks` (50 сл.) | Маг Магус (к.5). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:18` | Кевин | `[5]` | 1 | scripts/SkirmishRufin.cs (`OriginalKevin.Step`) | original: `OriginalKevinChecks` (50 сл.) | Маг Кевин (к.5, слот 7). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:19` | Гарик | `[6]` | 1 | scripts/SkirmishRufin.cs (`OriginalGarik.Step`) | original: `OriginalGarikChecks` (20 сл.) | Маг Гарик (к.6). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:20` | Эфил | `[8]` | 1 | scripts/SkirmishRufin.cs (`OriginalEfil.Step`) | original: `OriginalEfilChecks` (50 сл.) | Маг Эфил (к.8). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:21` | Кочет | `[2, 22]` | 2 | scripts/SkirmishRufin.cs (`OriginalKochet.Step`) | original: `OriginalKochetChecks` (30 сл.) | Маг Кочет (к.2, 22). В самой схватке отдельный сценарий квеста не прогнан. |
| `ARMY__03.DAT:22` | Фарих | `[3]` | 1 | scripts/SkirmishRufin.cs (`OriginalMage0.Step`) + `SkirmishScenery.cs` | original: `OriginalMage0Checks` | Боевой маг Фарих (к.3, орда). Нет отдельного сценарного теста схватки. |
| `ARMY__03.DAT:23` | Закир | `[3]` | 1 | scripts/SkirmishRufin.cs (`OriginalMage0.Step`) + `SkirmishScenery.cs` | original: `OriginalMage0Checks` | Боевой маг Закир (к.3, орда). Нет отдельного сценарного теста схватки. |
| `ARMY__03.DAT:24` | Рукопись 1 | `[1]` | 1 | scripts/SkirmishInventory.cs (`DrawManuscript`) + `SkirmishScenery.cs` | manuscript-scene: `ManuscriptSceneChecks`; `ManuscriptWindowChecks` | Рукопись 1 (к.1); открывает свиток прямо в игре. |
| `ARMY__03.DAT:25` | Рукопись 2 | `[7]` | 1 | scripts/SkirmishInventory.cs (`DrawManuscript`) + `SkirmishScenery.cs` | manuscript-scene: `ManuscriptSceneChecks`; `ManuscriptWindowChecks` | Рукопись 2 (к.7); открывает свиток прямо в игре. |
| `ARMY__03.DAT:26` | Рукопись 3 | `[9]` | 1 | scripts/SkirmishInventory.cs (`DrawManuscript`) + `SkirmishScenery.cs` | manuscript-scene: `ManuscriptSceneChecks`; `ManuscriptWindowChecks` | Рукопись 3 (к.9); открывает свиток прямо в игре. |
| `ARMY__03.DAT:27` | Дракон | `[10, 21]` | 2 | scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Dragon`) | skirmish-ai: `SceneryChecks` (проверить бой с драконом: нет отдельного сценария убийства) | Дракон в пещере (к.10, 21). |
| `ARMY__03.DAT:28` | Генератор | `[2, 3, 4, 6, 8, 10]` | 13 | scripts/SkirmishBirds.cs (`InitializeBirds`) | skirmish-ai: `BirdChecks` | Генератор воронов. |
| `ARMY__03.DAT:29` | Сундук+птицы | `[2, 3, 4, 6, 8, 21]` | 10 | scripts/SkirmishScenery.cs + `SkirmishRockfall.cs` (`OriginalObjectScripts.Chest`) | skirmish-ai: `ContainerChecks`; `SceneryChecks` | Сундук с птицами (`WRK 2A6B`). |
| `ARMY__03.DAT:30` | Кувшин+золото | `[1, 2, 4, 5, 6, 7, 8, 9]` | 12 | scripts/SkirmishContainers.cs + `SkirmishScenery.cs` | skirmish-ai: `ContainerChecks`; container-world: `ContainerWorldChecks` | Кувшин с золотом. |
| `ARMY__03.DAT:31` | Яма много. | `[2, 3, 4, 6, 8]` | 55 | scripts/SkirmishPits.cs (`InitializePits`, `MultiPitWrapper`) | skirmish-ai: `PitChecks` | Многоразовая яма-ловушка (`plane=0`). |
| `ARMY__03.DAT:33` | Кувшин+фантом | `[1, 2, 4, 7, 8, 9]` | 6 | scripts/SkirmishContainers.cs (`IsPhantomJug`) + `SkirmishScenery.cs` | skirmish-ai: `PhantomJugChecks` | Кувшин с фантомом (`WRK 2C6D`). |
| `ARMY__03.DAT:34` | Говорящее | `[5]` | 1 | scripts/SkirmishRockfall.cs (`OriginalObjectScripts.Talking`) | skirmish-ai: `FaunaChecks` (`TalkingChecks`) | Говорящий объект (к.5, `WRK 2D08`). |

## Есть на карте, но в порте не ведётся или не проверяется в схватке

- Шаблонов без обработчика в порте: **0**.

Есть unit/Unicorn-проверка скрипта, но нет отдельного теста внутри `Skirmish` на реальной карте:
- `ARMY__03.DAT:13` (Руфин, карты `[1]`): сейчас только `original: `OriginalRufinChecks` (300 сл.); skirmish: `DialogChecks``.
- `ARMY__03.DAT:14` (Онис, карты `[9]`): сейчас только `original: `OriginalOnisChecks` (100 сл.)`.
- `ARMY__03.DAT:15` (Ирвил, карты `[7]`): сейчас только `original: `OriginalIrvilChecks` (100 сл.)`.
- `ARMY__03.DAT:16` (Мирон, карты `[4]`): сейчас только `original: `OriginalMironChecks` (50 сл.)`.
- `ARMY__03.DAT:17` (Магус, карты `[5]`): сейчас только `original: `OriginalMagusChecks` (50 сл.)`.
- `ARMY__03.DAT:18` (Кевин, карты `[5]`): сейчас только `original: `OriginalKevinChecks` (50 сл.)`.
- `ARMY__03.DAT:19` (Гарик, карты `[6]`): сейчас только `original: `OriginalGarikChecks` (20 сл.)`.
- `ARMY__03.DAT:20` (Эфил, карты `[8]`): сейчас только `original: `OriginalEfilChecks` (50 сл.)`.
- `ARMY__03.DAT:21` (Кочет, карты `[2, 22]`): сейчас только `original: `OriginalKochetChecks` (30 сл.)`.
- `ARMY__03.DAT:22` (Фарих, карты `[3]`): сейчас только `original: `OriginalMage0Checks``.
- `ARMY__03.DAT:23` (Закир, карты `[3]`): сейчас только `original: `OriginalMage0Checks``.

## Что сделать Claude

1. При прогонах кампании добавить сценарные проверки схватки для 10 магов вне карты 1 (Онис, Ирвил, Мирон, Магус, Кевин, Гарик, Эфил, Кочет, Фарих, Закир) и для боя с драконом на карте 10.
2. Проверить актуальность командой `python3 tools/campaign_objects_coverage.py --check`.
