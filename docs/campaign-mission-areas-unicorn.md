# G58. Загрузчик кампании: сверка G50 с исполнением в Unicorn

Генератор: [verify_campaign_mission_areas.py](../tools/verify_campaign_mission_areas.py), фикстура: [campaign-mission-areas-unicorn.json](../tests/fixtures/campaign-mission-areas-unicorn.json), тест: [test_campaign_mission_areas_unicorn.py](../tests/test_campaign_mission_areas_unicorn.py).

## Итог

- Проверено миссий кампании: **12** (`SCENA_01..10, 21, 22`).
- Полных побайтовых совпадений `LE:2 0x097A..0x18CA` (3 920 Б) между G50 и непатченным `LE:1 2EEC..2F74 + 26C6..26E5`: **12 / 12**.
- Расхождения с `26C6..26E5`: **0** миссий.
- Ветер `LE:2 1C97..1C9E` (`LE:1 0x9E7D` в Unicorn): совпадает с G50 = **да** (`0000000000000000`, `19EB..19ED = [1, 1, 0]`).

## Таблица по 12 миссиям

| Файл | Слотов | `G50 SHA-256` | `Unicorn SHA-256` | Совпадает | Различия (с `26C6`) | Различия (без `26C6`) | Поля |
|---|---:|---|---|---|---:|---:|---|
| `SCENA_01.SCN` | 8 | `de61179fd9…` | `de61179fd9…` | да | 0 | 72 | — |
| `SCENA_02.SCN` | 8 | `4b59254579…` | `4b59254579…` | да | 0 | 72 | — |
| `SCENA_03.SCN` | 8 | `bcd6cb90ac…` | `bcd6cb90ac…` | да | 0 | 72 | — |
| `SCENA_04.SCN` | 8 | `8f21492faf…` | `8f21492faf…` | да | 0 | 72 | — |
| `SCENA_05.SCN` | 9 | `2319c0162d…` | `2319c0162d…` | да | 0 | 81 | — |
| `SCENA_06.SCN` | 8 | `369f600e53…` | `369f600e53…` | да | 0 | 72 | — |
| `SCENA_07.SCN` | 8 | `39776d0554…` | `39776d0554…` | да | 0 | 72 | — |
| `SCENA_08.SCN` | 8 | `6f89693668…` | `6f89693668…` | да | 0 | 72 | — |
| `SCENA_09.SCN` | 8 | `d4e5917f16…` | `d4e5917f16…` | да | 0 | 72 | — |
| `SCENA_10.SCN` | 8 | `895b0ed292…` | `895b0ed292…` | да | 0 | 72 | — |
| `SCENA_21.SCN` | 8 | `f074ac4bfe…` | `f074ac4bfe…` | да | 0 | 72 | — |
| `SCENA_22.SCN` | 8 | `84199770e4…` | `84199770e4…` | да | 0 | 72 | — |

## Что сделать Claude

- **Файл:** `scripts/OriginalScenarioLoad.cs` / `tests/CampaignLoaderChecks.cs`.
- **Точное изменение:** при подключении G50 использовать `tests/fixtures/campaign-mission-areas-unicorn.json` как независимое доказательство того, что `2EEC..2F74` и `26C6..26E5` дают ровно те же 3 920 Б `LE:2 0x097A..0x18CA` для всех 12 миссий (плюс учесть все поля из `diff_fields_summary`, если непусто).
- **Чем проверить:** `NORTHWIND_GAME="$GAME" python3 tools/verify_campaign_mission_areas.py --game "$GAME" --check` и `NORTHWIND_GAME="$GAME" python3 -m unittest tests/test_campaign_mission_areas_unicorn.py`.
