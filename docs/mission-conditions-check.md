# Условия победы и поражения по картам: порт против данных (G111)

Инструмент: [`tools/mission_conditions_audit.py`](../tools/mission_conditions_audit.py) (`--write`/`--check`), тест [`tests/test_mission_conditions.py`](../tests/test_mission_conditions.py) (падает, если пропадёт строка порта).

## 1. Общие и сюжетные условия

| ID | Карты | Условие | Оригинал | Код порта | Тест |
| --- | --- | --- | --- | --- | --- |
| `loss_leader_dead` | 1–10, 21, 22 | Гибель предводителя (`[1974]`, `+19 <= 0`, фаза `[19EA] == 0`) | `LE:1 44C0..4543` | `scripts/SkirmishMessages.cs:42` | `tests/MissionRulesChecks.cs, tests/CampaignEndingChecks.cs` |
| `loss_leader_mark` | 1–10, 21, 22 | Запись потери предводителя в блок эпизода (`FFh`) | `LE:1 44F9..4531` | `scripts/CampaignState.cs:28` | `tests/CampaignEndingChecks.cs` |
| `win_map10_exit` | 10 | Выход с карты 10 (`ARMY__00.WRK:3A9..3F0` → `FS:1A3` → `[1EC6]=3`) | `ARMY__00.WRK:3A9..3F0`, `LE:1 11D2E` | `scripts/SkirmishRockfall.cs:251` | `tests/CampaignEndingChecks.cs, tests/test_campaign_endings.py` |
| `win_region_110c8_adapter` | 1–10, 21, 22 | Победа по регионам (`>= 7` чистых, первый слот региона 2 `<= 1999`) — **G122 доказала, что `110C8` не зовётся в `NORWIND.EXE`!** | `LE:1 110C8..11150` (0 вызовов!) | `scripts/CampaignState.cs:40` | `tests/CampaignEndingChecks.cs, tests/OriginalCampaignRegionChecks.cs` |
| `region_growth_10bd4_adapter` | 1–10, 21, 22 | Рост/потери населения каждые 1024 шага — **G122 доказала, что `10BD4` не зовётся в `NORWIND.EXE`!** | `LE:1 10BD4..10CA0` (0 вызовов!) | `scripts/CampaignState.cs:39` | `tests/CampaignEndingChecks.cs` |
| `away_44c0_suppressed` | 1–10, 21, 22 | Пока предводитель на другой карте, `44C0` не засчитывает поражение (`11087`) | `LE:1 11087..110C7` | `scripts/SkirmishMessages.cs:36` | `tests/CampaignTourChecks.cs` |
| `map_exit_border` | 1–9, 21, 22 | Переход на соседнюю карту по краю (`92F1..9342` → `103EC`) | `LE:1 92F1`, `103EC`, `10799` | `scripts/SkirmishBorder.cs:19` | `tests/CampaignTourChecks.cs, tests/BorderCrossingSceneChecks.cs` |

## 2. Проверка по 12 картам (`assets/imported/maps/*/scenario.json`)

| Карта | Слотов | Выходы (`ARMY__00:27/28`) | Дракон | Поражение (`44C0`) | Переход / выход |
| --- | ---: | ---: | ---: | --- | --- |

## Что сделать Claude

1. Проверить по итогам **G122**, нужно ли убирать вызовы `10BD4` и `110C8` из `CampaignState.Advance` (`scripts/CampaignState.cs:39-40`), так как в `NORWIND.EXE` у обеих процедур **0 вызовов**.
2. Для карт `21` и `22` (подземные уровни, переходы без победы `11D2E`) — добавить явный тест конца пути через `CrossBorder` (`SkirmishBorder.cs:19`).
