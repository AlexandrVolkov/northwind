# Оставшиеся жёсткие сравнения слотов в `scripts/` (G74)

Отчёт сгенерирован автоматически командой `python3 tools/hardcoded_slots_audit.py --write`.

> **Уточнение 22.12:** B04 закрыт в `#973` — роли поселений берутся из сценария (`Skirmish.ScenarioRivalSlot`, режим `campaign-settlements`). Ниже перечислены только **оставшиеся** жёсткие сравнения с номерами слотов `0, 3, 4, 6, 7`, границей `< 8` и `Team == 1/4` в `scripts/*.cs`.

## Итог

- Найдено оставшихся мест: **12** (`высокая`: **5**, `средняя`: **4**, `низкая`: **3**).

## Таблица по важности

| ID | Важность | `файл:строка` | Что предполагает | На каких картах неверно | Чем заменить |
| --- | --- | --- | --- | --- | --- |
| S01 | **высокая** | `scripts/SkirmishAi.cs:45` | `SlotOfTeam(4)` возвращает жёсткий слот `7` | карта 5 (`s7` = маг Кевин, звери в `s8`) | `_lastSlot` (из `data/campaign_map_roles.json` `beast_slots[0]`) |
| S02 | **высокая** | `scripts/SkirmishCampaign.cs:109` | в цикле `CampaignArmyStates` жёстко `8` участников | карта 5 (9 слотов — `s8` пропускается) | `for (int slot = 0; slot < _participantCount; slot++)` |
| S03 | **высокая** | `scripts/SkirmishCampaign.cs:338` | любой чужой прибывающий объект получает `Team = 1` | карты 2, 5, 7, 8, 9, 22 (соперник `s5`/орда `s4`/звери `s6..8`) | `Team = TeamOfSlot(owner)` |
| S04 | **высокая** | `scripts/SkirmishContainers.cs:144` | в `Other(owner)` жёсткий предел `8` участников | карта 5 (9 слотов — `s8` отсекается) | `owner < _participantCount` |
| S05 | **высокая** | `scripts/Skirmish.cs:8` | `EnemySlot` по умолчанию `3` | карты 10 и 21 (`s3` пуст); карты 2, 5, 7, 8, 9, 22 (несколько ИИ-поселений) | брать из `data/campaign_map_roles.json` `ai_settlement_slots` (первый активный слот ИИ) |
| S06 | **средняя** | `scripts/SkirmishMain.cs:269` | `HordeSlot` жёстко задан как `4` | карты 3, 7, 8, 9, 10 (у `s4` Теймур `scn_character = 1`, не `4`) | `campaign_map_roles.json` `horde_slots` (`-1`, если орды нет) |
| S07 | **средняя** | `scripts/SkirmishFauna.cs:14` | `IsFaunaSlot` жёстко включает слоты `6` и `7` | карта 5 (`s6` Магус, `s7` Кевин — оба маги, звери только в `s8`) | разделить `mage_slots` и `beast_slots` по `campaign_map_roles.json` (или `char == 2` / `char == 6`) |
| S08 | **средняя** | `scripts/Skirmish.cs:354` | `Objective` ищет замок только в `Team == 1` | карты 2, 5, 7, 8, 9, 22 (`Team == 2` игнорируется); 10 и 21 (замков нет) | ориентироваться на `castles` из `campaign_map_roles.json` и выход карты 10 (`ARMY__00:24`) |
| S09 | **средняя** | `scripts/Skirmish.cs:909` | проверочная `LocalVictory` учитывает только `Team == 1` | карты 2, 5, 7, 8, 9, 22 (при включённом `LocalVictory` игнорируется `Team == 2`) | оставить только для проверочного режима или проверять все ИИ-поселения (`Team is 1 or 2`) |
| S10 | **низкая** | `scripts/SkirmishCaptives.cs:31` | сюжетные объекты получают жёсткую команду `4` (и `SlotOfTeam(4)=7`) | карта 5 (`s7` = маг Кевин; на остальных картах безопасно как нейтральная группа) | `Team = TeamOfSlot(objOwner)` (владелец из `+3` записи сценария) |
| S11 | **низкая** | `scripts/SkirmishFauna.cs:31` | дикие животные получают жёсткую команду `4` | карта 5 (сценарий ставит зверей в `s8`, `TeamOfSlot(4)` вернёт `7`) | `Team = TeamOfSlot(slot.SlotIndex)` |
| S12 | **низкая** | `scripts/SkirmishGroundItems.cs:57` | предметы на земле получают жёсткую команду `4` | карта 5 (владелец предмета в `s6`/`s7` отличается от `s8`) | `Team = TeamOfSlot(owner)` |

## Что сделать Claude

1. **Первым делом (карта 5, 9 слотов):** закрыть **S01** (`SkirmishAi.cs`), **S02** (`SkirmishCampaign.cs` `< 8`) и **S04** (`SkirmishContainers.cs` `< 8`), чтобы `s8` (звери) не подменялся на `s7` (маг Кевин) и не обрезался.
2. **Прибытие и роли:** закрыть **S03** (`Team = TeamOfSlot(owner)` в `SkirmishCampaign.cs`), затем **S05–S08** через `data/campaign_map_roles.json` (G69).
3. **Проверка:** после правок прогнать `python3 tools/hardcoded_slots_audit.py --check` и `tests/test_hardcoded_slots.py`.
