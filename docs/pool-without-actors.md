# Записи цепочек пула без `SkirmishActor` (G102)

Инструмент: [`tools/pool_without_actors_audit.py`](../tools/pool_without_actors_audit.py) → [`tests/fixtures/pool-without-actors.json`](../tests/fixtures/pool-without-actors.json).

- Проверено карт: **12** (участники `0..8`).
- Всего объектов в сценариях: **2002**.
- Записей пула без `SkirmishActor`: **175** (7 шаблонов).

> Примечание: пленники `ARMY__01:20, 21` ([`SkirmishCaptives.cs:32`](../scripts/SkirmishCaptives.cs)) и предметы на земле `ARMY__00:15, 28, 29` ([`SkirmishGroundItems.cs:58`](../scripts/SkirmishGroundItems.cs)) **имеют** `SkirmishActor` и поэтому в этот список не входят.

## 1. Сводка по шаблонам без `SkirmishActor`

| Шаблон | Кол-во | Коллекция порта | Где создаётся |
| --- | ---: | --- | --- |
| `ARMY__00.DAT:24` | 2 | `_rockfalls` | Выход карты 10 (SkirmishRockfall.cs) |
| `ARMY__03.DAT:2` | 14 | `_rockfalls` | Триггер камнепада (SkirmishRockfall.cs:27) |
| `ARMY__03.DAT:12` | 27 | `_pits` | Яма-ловушка (SkirmishPits.cs:26) |
| `ARMY__03.DAT:28` | 13 | `_ravenGenerators` | Генератор воронов (SkirmishBirds.cs) |
| `ARMY__03.DAT:31` | 55 | `_pits` | Мульти-яма (SkirmishPits.cs:26) |
| `ARMY__03.DAT:34` | 1 | `_rockfalls` | Квестовый камнепад (SkirmishRockfall.cs) |
| `ARMY__05.DAT:1` | 63 | `_generators` | Генератор птиц (SkirmishBirds.cs) |

## 2. Таблица по картам (участники `0..8`)

| Карта | Объектов | Без `SkirmishActor` | По слотам (`слот: шаблон×кол-во`) |
| --- | ---: | ---: | --- |
| `01` | 80 | **9** | p6: `ARMY__03.DAT:12`×2, `ARMY__03.DAT:2`×1; p7: `ARMY__05.DAT:1`×6 |
| `02` | 246 | **20** | p6: `ARMY__03.DAT:12`×2, `ARMY__03.DAT:28`×2, `ARMY__03.DAT:31`×9; p7: `ARMY__05.DAT:1`×7 |
| `03` | 449 | **26** | p4: `ARMY__03.DAT:28`×4, `ARMY__03.DAT:31`×15; p7: `ARMY__05.DAT:1`×7 |
| `04` | 131 | **19** | p6: `ARMY__03.DAT:2`×6, `ARMY__03.DAT:28`×2, `ARMY__03.DAT:31`×6; p7: `ARMY__05.DAT:1`×5 |
| `05` | 282 | **10** | p6: `ARMY__03.DAT:2`×3, `ARMY__03.DAT:34`×1, `ARMY__05.DAT:1`×1; p8: `ARMY__05.DAT:1`×5 |
| `06` | 243 | **28** | p6: `ARMY__03.DAT:2`×2, `ARMY__03.DAT:28`×2, `ARMY__03.DAT:31`×17; p7: `ARMY__05.DAT:1`×7 |
| `07` | 76 | **7** | p6: `ARMY__03.DAT:2`×1; p7: `ARMY__05.DAT:1`×6 |
| `08` | 314 | **16** | p6: `ARMY__03.DAT:28`×2, `ARMY__03.DAT:31`×8; p7: `ARMY__05.DAT:1`×6 |
| `09` | 82 | **9** | p6: `ARMY__03.DAT:2`×1; p7: `ARMY__05.DAT:1`×8 |
| `10` | 36 | **24** | p6: `ARMY__00.DAT:24`×2, `ARMY__03.DAT:12`×21, `ARMY__03.DAT:28`×1 |
| `21` | 12 | **0** | — |
| `22` | 51 | **7** | p6: `ARMY__03.DAT:12`×2; p7: `ARMY__05.DAT:1`×5 |

## 3. Функции оригинала, которые ходят по цепочкам

| Функция | Влияние пропуска для игрока |
| --- | --- |
| `F1F8` (сдача / передача объектов) | Передаёт объекты владельца, кроме `0xC8024`/класс `0xF`/разрушенных. В порте (`SkirmishMessages.Surrender`) ходит только по `Actors` — записи без актёра остаются у прежнего владельца. |
| `D453` (перепись ИИ) | Считает нагрузку `+28`, поддержку ферм `+2C` и границы территории `+C9..+CC`. Не-актёры (`_pits`, `_generators`, `_rockfalls`, `_camps`) не являются зданиями с поддержкой ферм; `_camps` учитываются в `_campRecords`. |
| `9A8E` (поиск/обход цепочки) | Видит записи пула без актёра; порт ищет по `Actors`. |
| `B319` (подсчёт юнитов/строений) | Считает записи цепочки; не-актёры (`_camps` и невидимые триггеры) пропускаются портом. |
| `C439` (поиск ближайшего здания) | Фильтрует по `DAT[40]` — невидимые генераторы и ямы отсеиваются флагами, лагерь орды `ARMY__00:23` живёт отдельно в `_campRecords`. |
| `42BB` (обход пула) | В порте записи без актёра (`_camps`, `_pits`, `_rockfalls`, `_generators`, `_ravenGenerators`) идут через таблицу `_scripts` (`#997`). |

## Что сделать Claude

1. Главный риск — [`SkirmishMessages.Surrender`](../scripts/SkirmishMessages.cs) (`F1F8`): если когда-либо сдастся владелец лагеря `ARMY__00:23`, ям `ARMY__03:12,31` или генераторов, записи без `SkirmishActor` останутся у прежнего владельца (об этом уже прямо сказано в комментарии `SkirmishMessages.cs:127`).
2. Тест [`tests/test_pool_without_actors.py`](../tests/test_pool_without_actors.py) фиксирует точный набор из 175 записей и упадёт при появлении новых таких записей.
