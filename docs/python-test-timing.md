# G61. Время Python-проверок: профиль, кэш и ускорения

Кэш метаданных: [game_parse_cache.py](../tools/game_parse_cache.py), снимок замеров: [python-test-timing.json](../tests/fixtures/python-test-timing.json), тест: [test_python_test_timing.py](../tests/test_python_test_timing.py).

## Главный вывод

- Замерены все **160** модулей `tests/test_*.py` (таймаут `25s` на модуль; сумма с ограничением: **`446.24s`**, 6 модулей превысили `25s`).
- **`analyze(GAME_DIR)` занимает всего `0.012s` (12 мс)** — основной тормоз полного прогона `unittest discover` (**12–16 мин**) не в разборе `NORWIND.EXE`, а в **повторной инициализации Unicorn (TCG) в каждом тесте** и тяжёлых подпроцессных пересборках (например, `all-maps.json` = **`21.575s`**).
- В [game_parse_cache.py](../tools/game_parse_cache.py) внедрён контентно-адресованный кэш **только JSON-метаданных** в `build/game_parse_cache/` (без сырых `.bin`, в `.gitignore`; любая мутация файла в тесте саботажа даёт новый `SHA-256`-ключ и гарантированно обходит кэш).

## Замеры «до / после» (наши инструменты)

| Модуль | До | После | Ускорение | Изменение |
|---|---:|---:|---:|---|
| `tests/test_fixture_audit.py` | `25.000s` (TIMEOUT (>25s)) | `2.747s` | **×9.10** | setUpClass cache for discover_catalog() + replaced 21.58s all-maps.json in fast-subset with efil.json + block16-row-step-direct.json |
| `tests/test_missing_pool_effects_oracles.py` | `1.098s` (cold cache) | `0.908s` | **×1.21** | Content-addressed metadata-only JSON cache in build/game_parse_cache/ via tools/game_parse_cache.py |

## Топ-10 самых медленных модулей

| # | Модуль | Время (до) | Статус | Владелец | Рекомендация без ослабления проверок |
|---:|---|---:|---|---|---|
| 1 | `tests/test_scenario_campaign_roundtrip.py` | `25.05s` | `TIMEOUT(>25s)` | Codex / C101 | Переиспользовать один экземпляр `Uc` с переустановкой памяти вместо создания нового на каждый сценарий |
| 2 | `tests/test_scenario_campaign_read.py` | `25.05s` | `TIMEOUT(>25s)` | Codex / C101 | Переиспользовать `Uc` между кейсами и вынести общую сборку мира в `setUpClass` |
| 3 | `tests/test_carrier_prologue.py` | `25.00s` | `TIMEOUT(>25s)` | Codex / C103 | Кэшировать компиляцию TCG (один `Uc` на класс) вместо запуска на каждый тест-метод |
| 4 | `tests/test_native_mutations.py` | `25.00s` | `TIMEOUT(>25s)` | Codex / C98–C100 | Запускать мутации параллельно или делить один `Uc` через snapshot/restore памяти |
| 5 | `tests/test_region_outcome.py` | `25.00s` | `TIMEOUT(>25s)` | Claude / Codex | Переиспользовать `Uc` между прогонами исходов регионов |
| 6 | `tests/test_fixture_audit.py` | `25.00s` | `TIMEOUT(>25s)` | Gemini / G13 (внедрено) | Убран дубль `discover_catalog()` (`setUpClass`) и тяжёлый `all-maps.json` (`21.58s`) из fast-subset: `>25.0s → 2.75s` (~9.4× быстрее) |
| 7 | `tests/test_scenario_objects.py` | `14.45s` | `rc=0` | Codex / C101 | Общий `Uc` в `setUpClass` для чтения объектов сценария |
| 8 | `tests/test_corpse_decay.py` | `13.14s` | `rc=0` | Claude / Codex | Общий `Uc` в `setUpClass` для распада трупов |
| 9 | `tests/test_scenario_object_initialize.py` | `12.99s` | `rc=0` | Codex / C101 | Общий `Uc` в `setUpClass` и единый парсинг SCN |
| 10 | `tests/test_world_step_extended.py` | `12.60s` | `rc=0` | Gemini / G17 | 2 живых многотактовых прогона Unicorn (`route-replan` + саботаж `9727`); дальнейшее ускорение — общий snapshot базового `Uc` |

## Что сделать Claude

- **Файлы:** чужие медленные модули из топ-10 (`test_scenario_campaign_roundtrip.py`, `test_scenario_campaign_read.py`, `test_carrier_prologue.py`, `test_native_mutations.py`, `test_region_outcome.py`, `test_scenario_objects.py`, `test_corpse_decay.py`, `test_scenario_object_initialize.py`).
- **Точное изменение:** перевести перечисленные Unicorn-тесты на переиспользование одного `Uc` в `setUpClass` (или `tools/game_parse_cache.py` для повторного чтения `analyze()`), а `unittest discover` запускать шардированно по группам. Наши правки в `tests/test_fixture_audit.py` и `tools/verify_missing_pool_effects.py` уже применены.
- **Чем проверить:** `NORTHWIND_GAME="$GAME" python3 -m unittest tests/test_fixture_audit.py tests/test_missing_pool_effects_oracles.py tests/test_python_test_timing.py` (все три суммарно ~**4 s**).
