# Журнал Gemini

Записи по шаблону из [gemini.md](gemini.md#шаблон-записи-в-gemini-logmd), новые — внизу.

## G1: Аудит загрузки сценариев — 2026-12-20
Коммиты: 9b9c79d0
Сделано: создан инструмент `tools/scenario_load_audit.py` (вывод отчёта и пообъектного TSV `--objects`), сгенерирован отчёт `docs/scenario-load-audit.md` по всем 12 импортированным картам (карта 01 в `assets/imported/scenario.json` и карты 02–10, 21, 22 в `assets/imported/maps/*/scenario.json`), добавлен тест `tests/test_scenario_load_audit.py`.
Доказательства: правила выведены напрямую из `scripts/Skirmish.cs:395-408,678-679`, `scripts/SkirmishMain.cs:215-225`, `scripts/SkirmishRival.cs:13-21`, `scripts/SkirmishHorde.cs:22-38`, `scripts/SkirmishFauna.cs:14-34`, `scripts/SkirmishBirds.cs:27-39`, `scripts/SkirmishScenery.cs:9-14,26-42`, `scripts/SkirmishPits.cs:16-28`, `scripts/SkirmishRockfall.cs:17-29`, `data/skirmish.json`. Команда построения: `python3 tools/scenario_load_audit.py --write`. Итог: из 2002 объектов не загружено 8 объектов, 6 шаблонов (`слот не грузится`: 3 объекта / 2 шаблона; `шаблон не известен схватке`: 5 объектов / 4 шаблона).
Поломка: в `docs/scenario-load-audit.md` вручную подменено «не загружено: 8 объектов» → «7 объектов»; тест `test_report_is_up_to_date` упал с `AssertionError`, после перегенерации прошёл. Также добавлены синтетические проверки в `test_synthetic_loaders_and_reasons`.
Не подтверждено / допущения: проверены только игровые загрузчики активных сущностей (`SkirmishMain.Restart`: `Fauna=true`, `Pits=true`, `HordeSlot=4`, `PlayerSlot=0`, `EnemySlot=3`); `BuildObjectPool` (`scripts/Skirmish.cs:353-380`) и `OriginalOccupancySnapshot.Build` читают все записи пассивно.
Проверки: `python3 -m unittest tests/test_scenario_load_audit.py -v` — 4/4 OK. Godot и Unicorn не запускались (не требуются для G1; Unicorn и Godot отсутствуют в контейнере).
Находки для Claude:
- Незагруженные объекты: карта 01 слот 0 `ARMY__03.DAT:3` (Фантом); карты 02 и 22 слот 6 `ARMY__01.DAT:20` (Закованный воин); карта 04 слот 6 `ARMY__00.DAT:15` (Болезнь); карта 05 слот 6 `ARMY__00.DAT:28` (Шар прозрения); карта 06 слот 6 `ARMY__01.DAT:21` (Тюрьма); карта 10 слот 6 `ARMY__00.DAT:24` (Выход ×2).
- `InitializePits` (`scripts/SkirmishPits.cs:19`) проверяет `s.SlotIndex is 6 or 7` (плюс `HordeSlot`), а не `IsFaunaSlot` (слот 8 на карте 5 не охвачен); `InitializeRockfalls` (`scripts/SkirmishRockfall.cs:20`) проверяет только `6 or 7` (без `IsFaunaSlot` и `HordeSlot`).
- `ScenarioRivalSlot` (`scripts/SkirmishRival.cs:15-21`) выбирает только один слот соперника; если на карте появятся два поселения-соперника, второе не загрузится.
