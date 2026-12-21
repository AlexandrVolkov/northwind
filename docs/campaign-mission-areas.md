# G50: Области памяти загрузчика кампании, выводимые без запуска игры

Продолжение [G42 (`campaign-loader.md`)](campaign-loader.md) и [G27 (`campaign-memory-gaps.md`)](campaign-memory-gaps.md).
Сгенерировано инструментом [`tools/campaign_mission_areas.py`](../tools/campaign_mission_areas.py) по `NORWIND.EXE`,
`data/original_ai.json`, `tests/fixtures/rng-sequence.json` и всем **12** файлам `SCENA_XX.SCN` кампании.
Сырые байты EXE/SCN в Git не хранятся — только размеры и `SHA-256`.

## 1. Сверка с G27 (`tests/fixtures/campaign-memory-gaps.json`)

- Всего областей в G27: **22** (Tier 1: 15, Tier 2: 1, Tier 3: 4, Tier 4: 2).
- Построено и сверено побайтно с `NORWIND.EXE` (`static` / `export` из Tier 1): **15 / 15** областей (100 % совпадение `data/original_ai.json` и констант).
- Построено для **всех 12 карт кампании** (`SCENA_01..10, 21, 22`): таблица участников `LE:2 097A..18C9` (3920 Б, по правилу `LE:1 0x2DF8` + `26DD`), `LE:2 19E8..19EC` (5 нулей), `LE:3 3CDA..3CDD` (4 нуля) и стартовый ветер `LE:2 1C97..1C9E` (вычисленный непатченным `LE:1 0x9E7D` в Unicorn).
- Зависят от хоста/DPMI (`LE:2 064C/0696/069E`, `1CAD`, `LE:3 908D`): не выводятся из файлов миссии (см. G42 §3.4).

## 2. Статические и экспортируемые области (Tier 1, 15 / 15)

| Вид | Диапазон | Размер | `SHA-256` (префикс 16) | Сверка с экспортом/константой | Описание |
|---|---|---:|---|---|---|
| `export` | `LE:2 0x287E..0x297D` | 256 | `fbefee21115d4c6f` | совпадает | Таблица арктангенса (ArctangentHex) |
| `export` | `LE:2 0x297E..0x2A7D` | 256 | `908b529108dcbcd3` | из `NORWIND.EXE` (`SHA-256` зафиксирован) | Таблица ГПСЧ (rng-sequence.json) |
| `export` | `LE:2 0x2A7E..0x2ABF` | 66 | `e7b0a56180d9bd40` | совпадает | Полупериод синуса (SineHex + концевой 0x0000) |
| `export` | `LE:3 0x3D55..0x3E2C` | 216 | `c015f5bd2cee3c79` | совпадает | Строи отрядов ИИ (Formations) |
| `export` | `LE:3 0xED43..0xF02D` | 747 | `2be8aa1ae0d496e1` | совпадает | Таблица характеров ИИ (9 × 0x53 Б) |
| `export` | `LE:3 0xF02E..0xF069` | 60 | `5afdb2eea1d1215e` | совпадает | ID сообщений отрядов ИИ (SquadMessagesHex) |
| `export` | `LE:3 0xF0E6..0xF0EA` | 5 | `1c71226f397ae9c6` | совпадает | Классы армий военного запроса 7 (ArmyClassesHex) |
| `export` | `LE:3 0xF0F8..0xF148` | 81 | `532ea3e0cd06b965` | совпадает | Шаблоны укреплений (Fortifications) |
| `static` | `LE:2 0x0168..0x02C7` | 352 | `df4b7ce70581986d` | из `NORWIND.EXE` (`SHA-256` зафиксирован) | Шаблоны имён файлов (work.spr .. save\game_00 .sav) |
| `static` | `LE:2 0x272D..0x279B` | 111 | `9ed86ec0a819f770` | из `NORWIND.EXE` (`SHA-256` зафиксирован) | Состояние поиска пути (2730=FF, 2735=FF) |
| `static` | `LE:3 0x018C..0x01D0` | 69 | `310c9d240d225008` | из `NORWIND.EXE` (`SHA-256` зафиксирован) | Шаблон окна/виджетов 18C (mode=0x64) |
| `static` | `LE:3 0x4168..0x4169` | 2 | `96a296d224f285c6` | совпадает | Флаг демо-режима (4168) и паузы (4169) = 0 |
| `static` | `LE:3 0x6BC6..0x6BCE` | 9 | `ef49ed0707e0c4f3` | совпадает | Имя файла звуков карты (MAP_1.FX\0) |
| `static` | `LE:3 0x908E..0x908E` | 1 | `3e151409ace91cb3` | совпадает | Скорость игры = 0xFD |
| `static` | `LE:3 0x9099..0x90AB` | 19 | `9f83412475f4342b` | совпадает | Заголовочная строка сохранения = 19 × 0xFF |

## 3. Стартовый ветер `LE:2 1C97..1C9E` (`2481 → 9E7D`, Unicorn)

- Вход: `19E8..19ED = 0`, `1C8E..1C9E = 0`, реальная таблица ГПСЧ `LE:2 297E..2A7D`.
- Результат: `dx = 0`, `dy = 0`, байты `0000000000000000`, `SHA-256` = `af5570f5a1810b7a`, индексы ГПСЧ `19EB..19ED` после = `[1, 1, 0]`.

## 4. Области миссий для всех 12 карт кампании (`SCENA_XX.SCN`)

| Файл SCN | Карта | Слотов | Нейтр. слот | `SHA-256` таблицы `097A..18C9` (3920 Б) | `19E8..19EC` | `1C97..1C9E` | `3CDA..3CDD` |
|---|---|---:|---:|---|---|---|---|
| `SCENA_01.SCN` | `map_1   .map` | 8 | 7 | `de61179fd966efbd` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_02.SCN` | `map_2   .map` | 8 | 7 | `4b59254579c4e23d` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_03.SCN` | `map_3   .map` | 8 | 7 | `bcd6cb90ace460a7` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_04.SCN` | `map_4   .map` | 8 | 7 | `8f21492faf53dc0c` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_05.SCN` | `map_5   .map` | 9 | 8 | `2319c0162d734f7b` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_06.SCN` | `map_6   .map` | 8 | 7 | `369f600e53c1a0d1` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_07.SCN` | `map_7   .map` | 8 | 7 | `39776d0554857765` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_08.SCN` | `map_8   .map` | 8 | 7 | `6f896936688fe1c7` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_09.SCN` | `map_9   .map` | 8 | 7 | `d4e5917f16be46d1` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_10.SCN` | `map_10  .map` | 8 | 7 | `895b0ed292149e92` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_21.SCN` | `map_21  .map` | 8 | 7 | `f074ac4bfeb84158` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |
| `SCENA_22.SCN` | `map_22  .map` | 8 | 7 | `84199770e46ebc20` | `8855508aade1` | `af5570f5a181` | `df3f619804a9` |

## 5. Команды воспроизведения

```bash
python3 tools/campaign_mission_areas.py --game /tmp/game/Program_Executable_Files --write
python3 tools/campaign_mission_areas.py --check
python3 -m unittest tests/test_campaign_mission_areas.py
```

## Что сделать Claude

1. **Заменить синтетическую инициализацию `LE:2`/`LE:3` на реальную базу (Tier 1 из G42):** в [`scripts/OriginalScenarioLoad.cs`](../scripts/OriginalScenarioLoad.cs) загружать 8 таблиц из `data/original_ai.json` / `rng-sequence.json` и 7 статических блоков из §2, проверяя совпадение их `SHA-256` с фикстурой [`tests/fixtures/campaign-mission-areas.json`](../tests/fixtures/campaign-mission-areas.json).
   - Проверка: `python3 tools/campaign_mission_areas.py --check` и `dotnet run --project tests/Northwind.Tests.csproj -- original-campaign`.
2. **Обнулять `LE:2 097A..18C9` перед `2DF8` и проверять все 12 `SCENA_XX.SCN`:** добавить в C#-тест загрузчика сравнение `SHA-256` таблицы участников (без указателей `+09/+0E`), `19E8..19EC`, `1C97..1C9E` (после `2481 → 9E7D`) и `3CDA..3CDD` с 12 записями `missions` в `tests/fixtures/campaign-mission-areas.json`.
   - Проверка: `dotnet run --project tests/Northwind.Tests.csproj -- original-campaign` и `dotnet run --project tests/Northwind.Tests.csproj -- complete-save`.
